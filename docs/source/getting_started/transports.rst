**************************************************
Connect, Authenticate and Write Your Own Transport
**************************************************

The client does not depend on any HTTP library.
It builds the requests and parses the responses, and leaves sending them over the wire to a transport.
The transport also takes care of everything around the connection: the authentication, the certificates, the proxies, the timeouts and the retries.

The Ready-Made Transport
========================

:py:class:`aas_client3_2.requests_transport.RequestsTransport` sends the requests through a :py:class:`requests.Session`, which you configure as usual with `requests`_:

.. _requests: https://pypi.org/project/requests/

.. code-block:: python

    import contextlib
    import dataclasses
    import urllib.parse
    from typing import Iterator

    import requests

    from aas_client3_2 import (
        http as aas_client_http,
        requests_transport as aas_client_requests_transport,
        submodel_repository as aas_client_submodel_repository,
    )

    session = requests.Session()

    # Basic authentication, or any other authentication of requests:
    session.auth = ("user", "password")

    # Headers sent with every request, for example, an API key:
    session.headers["X-API-Key"] = "my-secret-key"

    transport = aas_client_requests_transport.RequestsTransport(
        session, timeout=10.0
    )

    server = aas_client_http.Server(
        transport=transport, base_url="http://localhost:5005"
    )

The certificate of the server is checked against ``session.verify``, and a client certificate for mutual TLS is given in ``session.cert``.
For OAuth 2 and OpenID Connect, use the sessions of `authlib`_ or `requests-oauthlib`_, which are both sub-classes of :py:class:`requests.Session`, and refresh the tokens for you.

.. _authlib: https://pypi.org/project/Authlib/

.. _requests-oauthlib: https://pypi.org/project/requests-oauthlib/

The client never caches the credentials and never retries: every request, and every page of a listing, goes through the transport anew.

Write Your Own Transport
========================

A transport is any object with the method ``send`` of :py:class:`aas_client3_2.http.Transport`.
It gives the response as a context manager, so that the body can be streamed, and the connection is released at the end of the context.

The simplest transports wrap another one.
For example, a transport which logs the requests:

.. code-block:: python

    class LoggingTransport:
        def __init__(self, inner: aas_client_http.Transport) -> None:
            self.inner = inner

        @contextlib.contextmanager
        def send(
            self, request: aas_client_http.Request
        ) -> Iterator[aas_client_http.StreamedResponse]:
            with self.inner.send(request) as response:
                print(
                    f"{request.method} {request.url} -> {response.status_code}"
                )
                yield response


    logged_server = aas_client_http.Server(
        transport=LoggingTransport(transport),
        base_url="http://localhost:5005",
    )

    page = aas_client_submodel_repository.get_all_submodels(
        logged_server, limit=1
    )
    # Prints: GET http://localhost:5005/submodels?limit=1 -> 200

To use another HTTP library, such as `httpx`_, implement ``send`` with it; see the source of :py:mod:`aas_client3_2.requests_transport` for a complete example.

.. _httpx: https://pypi.org/project/httpx/

Refresh a Token
===============

If you obtain the tokens yourself, a wrapping transport can ask for the current token on every request, and retry once with a fresh token if the server responds with 401.
The bodies of the requests can be iterated anew, so the retry also works for the uploads of large files.
The transport adds the token only to the requests to the origin of the server, so that it never reaches another host; the ready-made transport drops the token itself if it follows a redirect to another host.
The origins are compared as text, so write the port in the origin as the server's URLs do, either both with the default port (such as ``:443``) or both without it:

.. code-block:: python

    class TokenProvider:
        """Give the current token, e.g., from your identity provider."""

        def token(self) -> str:
            return "my-token"

        def invalidate(self) -> None:
            """Forget the token, so that the next call obtains a new one."""


    def with_token(
        request: aas_client_http.Request, token: str
    ) -> aas_client_http.Request:
        headers = dict(request.headers)
        headers["Authorization"] = f"Bearer {token}"
        return dataclasses.replace(request, headers=headers)


    def origin_of(url: str) -> str:
        """Give the scheme, the host and the port of url, such as "https://a.com"."""
        parts = urllib.parse.urlsplit(url)
        return f"{parts.scheme}://{parts.netloc}".lower()


    def is_at(url: str, origin: str) -> bool:
        """Check that url starts with origin, followed by its path."""
        # Compare the text, as the HTTP library reads the host differently from
        # urlsplit in URLs such as "http://other.example\@localhost:5005/".
        return url.lower().startswith(origin + "/")


    class BearerTransport:
        def __init__(
            self,
            inner: aas_client_http.Transport,
            origin: str,
            provider: TokenProvider,
        ) -> None:
            self.inner = inner
            # Such as the base URL; the path is ignored.
            self.origin = origin_of(origin)
            self.provider = provider

        @contextlib.contextmanager
        def send(
            self, request: aas_client_http.Request
        ) -> Iterator[aas_client_http.StreamedResponse]:
            if not is_at(request.url, self.origin):
                # Never send the token to another host.
                with self.inner.send(request) as response:
                    yield response
                return

            with self.inner.send(
                with_token(request, self.provider.token())
            ) as response:
                if response.status_code != 401:
                    yield response
                    return

            # The first connection is released before the retry.
            self.provider.invalidate()
            with self.inner.send(
                with_token(request, self.provider.token())
            ) as response:
                yield response


    authenticated_server = aas_client_http.Server(
        transport=BearerTransport(
            transport, "http://localhost:5005", TokenProvider()
        ),
        base_url="http://localhost:5005",
    )

If the token is still refused after the refresh, the client raises :py:class:`~aas_client3_2.errors.Unauthorized` with the response, including its header ``WWW-Authenticate``.

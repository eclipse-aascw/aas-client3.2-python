**********
Change Log
**********
Unreleased
==========
* The testing client no longer requires ``Location`` on a 201 of ``PutAssetAdministrationShell``, since the shell is created at the URL of the request (RFC 9110, section 15.3.2).
* The client raises a ``ValueError`` before sending if an identifier in a path is empty, since the empty segment would address the collection; for example, ``delete_submodel_by_id(server, "")`` sent ``DELETE /submodels/``.
* The client raises a ``ValueError`` before sending if an ID-short path, or a handle of an operation or a bulk operation, is ``""``, ``"."`` or ``".."``, since the servers resolve the dot segments; deleting the element ``..`` deleted the whole submodel. The testing client checks the same in its preconditions, and refuses a location of a status with such a handle.
* The ValueOnly serialization raises a ``ValueError`` for a number which is not valid for its XSD type, such as ``"1e3"`` for an ``xs:decimal`` or ``"1000"`` for an ``xs:byte``, and for an ``xs:decimal`` whose JSON number would have another value, such as ``12345678901234567.89``. Before, such values were sent converted or rounded.
* The client ignores the properties of a paged result which the server adds, such as ``totalCount`` in ``paging_metadata``, instead of raising ``UnexpectedResponse``.
* The client raises ``UnexpectedResponse`` for a page without ``result`` but with another property, such as a misspelled ``results``, instead of giving an empty page.
* The client refuses the result of an asynchronous invocation at a location with a backslash in its authority, such as ``http://other.example\@localhost/``, which ``urlsplit`` and ``requests`` read as different hosts.
* The client accepts a ValueOnly page of submodel elements given as a JSON object keyed by the ID-shorts, as the OpenAPI gives it, besides the array of single-key objects.
* The client takes the file name of a download from ``X-FileName`` when ``Content-Disposition`` gives none.
* A query time whose UTC offset has seconds, such as the local mean time before about 1900, is sent in UTC, since RFC 3339 has no such offsets.
* The client accepts a location of the status of an asynchronous invocation with ``/$value`` appended, which some servers give for a ValueOnly invocation; the testing client reports it, since Part 2 does not define it.
* The ``BearerTransport`` recipe in the documentation takes the origin of the server as a new argument, and sends the token only to that origin. If you copied the recipe, update your copy: the old one sent the token to every host, also to ``other.example`` for a URL such as ``http://other.example\@localhost:5005/``.

1.0.0rc1 (2026-10-28)
=====================
This is an initial version ready for first tests.

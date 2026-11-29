************
Introduction
************

This is a client to interact with servers of Asset Administration Shells (AAS) over `the HTTP/REST API, version 3.2`_, in Python.

.. _the HTTP/REST API, version 3.2: https://industrialdigitaltwin.io/aas-specifications/IDTA-01002/v3.2/index.html

The client works with the types of `aas-core3.2`_, so you can directly send and receive the AAS models you create, verify and de/serialize with it.

.. _aas-core3.2: https://github.com/eclipse-aascw/aas-core3.2-python

The client does not depend on any particular HTTP library.
You bring your own transport, which also takes care of the authentication.

We document the architecture and the design decisions in: :doc:`Design <design>`.

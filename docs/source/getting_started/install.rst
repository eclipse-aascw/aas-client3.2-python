************
Installation
************

Activate your virtual environment.

Install the client together with the ready-made transport based on `requests`_ by calling:

.. code-block::

    pip3 install aas-client3.2[requests]

.. _requests: https://pypi.org/project/requests/

This also installs `aas-core3.2`_, the SDK whose types the client sends and receives, so you can create, verify and de/serialize the AAS models with it.

.. _aas-core3.2: https://github.com/eclipse-aascw/aas-core3.2-python

The client itself does not depend on any HTTP library.
If you bring your own transport (see :doc:`transports`), install the client without the extra:

.. code-block::

    pip3 install aas-client3.2

If you want to check a server against the specification, also install the testing client (see :doc:`testing_client`):

.. code-block::

    pip3 install aas-testing-client3.2

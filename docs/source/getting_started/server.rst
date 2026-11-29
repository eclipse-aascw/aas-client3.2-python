**************
Start a Server
**************

The client works with any server which implements the AAS API.
If you do not have one at hand and just want to play around, you can start one on your machine.
The examples use the `Eclipse BaSyx Go components`_, which we start with Docker Compose.
You need Docker with Docker Compose, and the ports 5004 to 5011 free on your machine.
Clone the repository of the client, and start the servers from its root:

.. code-block::

    git clone https://github.com/eclipse-aascw/aas-client3.2-python.git
    cd aas-client3.2-python
    docker compose -f dev/live_tests/docker/docker-compose.yml up -d

This starts the AAS Repository at ``http://localhost:5004``, the Submodel Repository at ``http://localhost:5005``, the Concept Description Repository at ``http://localhost:5006``, the AAS Registry at ``http://localhost:5007``, the Submodel Registry at ``http://localhost:5008``, the Discovery at ``http://localhost:5009``, the AASX File Server at ``http://localhost:5010``, and the Serialization (AAS Environment) at ``http://localhost:5011``.
The servers share one database, so a shell which you create in the AAS Repository also shows up in the Serialization.

When you are done, stop the servers and remove their data with:

.. code-block::

    docker compose -f dev/live_tests/docker/docker-compose.yml down -v

.. _Eclipse BaSyx Go components: https://github.com/eclipse-basyx/basyx-go-components

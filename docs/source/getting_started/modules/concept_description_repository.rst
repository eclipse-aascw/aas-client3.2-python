**********************************
``concept_description_repository``
**********************************

:py:mod:`aas_client3_2.concept_description_repository` implements the Concept Description Repository API: it stores the concept descriptions, which define the meaning of the semantic IDs.

.. code-block:: python

    import requests

    import aas_core3_2.types as aas_types

    from aas_client3_2 import (
        concept_description_repository as aas_client_concept_description_repository,
    )
    from aas_client3_2 import (
        http as aas_client_http,
        requests_transport as aas_client_requests_transport,
    )

    server = aas_client_http.Server(
        transport=aas_client_requests_transport.RequestsTransport(
            requests.Session()
        ),
        base_url="http://localhost:5006",
    )

    temperature = aas_types.ConceptDescription(
        id="https://example.com/ids/cd/getting-started/temperature",
        id_short="Temperature",
        description=[
            aas_types.LangStringTextType(
                language="en",
                text="Temperature of the medium in degrees Celsius",
            )
        ],
    )
    aas_client_concept_description_repository.post_concept_description(
        server, temperature
    )

Get it back by its identifier:

.. code-block:: python

    got = aas_client_concept_description_repository.get_concept_description_by_id(
        server, temperature.id
    )
    print(got.id_short)
    # Prints: Temperature

Find the concept descriptions by their ID-short:

.. code-block:: python

    page = aas_client_concept_description_repository.get_all_concept_descriptions(
        server, id_short="Temperature"
    )
    for concept_description in page.over_result_or_empty():
        print(concept_description.id)

    # Prints:
    # https://example.com/ids/cd/getting-started/temperature

Change and delete them as the other identifiables:

.. code-block:: python

    got.id_short = "MediumTemperature"
    aas_client_concept_description_repository.put_concept_description_by_id(
        server, temperature.id, got
    )

    aas_client_concept_description_repository.delete_concept_description_by_id(
        server, temperature.id
    )

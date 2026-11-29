*******
Modules
*******

The client has one module per API of the specification, and every function of a module implements one operation of that API.
The chapters below introduce each module with a couple of examples; the :doc:`API reference <../../api/index>` lists all the functions.

Which module to use depends on the service you talk to:

* the repositories store the shells, the submodels and the concept descriptions:
  :doc:`aas_repository`, :doc:`submodel_repository` and :doc:`concept_description_repository`;
* the registries store the descriptors, which tell where the shells and the submodels live:
  :doc:`aas_registry`, :doc:`submodel_registry`, and :doc:`async_bulk` for their bulk operations;
* the endpoint of a single shell or submodel, as a registry gives it:
  :doc:`aas` and :doc:`submodel`;
* the other services:
  :doc:`discovery` to find the shells of an asset, :doc:`aasx_file_server` for the AASX packages, and :doc:`serialization` to export an environment;
* every service: :doc:`description` and :doc:`profiles` to find out what a server supports.

The remaining modules are the core of the client, introduced in the previous chapters:
:py:mod:`~aas_client3_2.http` (see :doc:`../transports`),
:py:mod:`~aas_client3_2.requests_transport` (see :doc:`../transports`),
:py:mod:`~aas_client3_2.errors` (see :doc:`../errors`),
:py:mod:`~aas_client3_2.pagination` (see :doc:`../pagination`), and
:py:mod:`~aas_client3_2.query_results` (see :doc:`submodel_repository`).

.. toctree::
   :maxdepth: 1

   aas_repository
   submodel_repository
   concept_description_repository
   aas_registry
   submodel_registry
   async_bulk
   aas
   submodel
   discovery
   aasx_file_server
   serialization
   description
   profiles

# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test a server which only this testing client uses, one call after another.

The modules mirror the modules of :py:mod:`aas_testing_client3_2` with the same
function names and signatures, and check the same contracts. On top of them,
the operations which change the server read the affected resource before and
after the call, and check the effect:

* the server stores what it accepted (such as that a submodel put by its
  identifier reads back the same),
* nothing else changes (such as that a deleted element is gone, while the other
  elements of the submodel stay as they were),
* a patch changes only what its content says (Part 2 notes that "values remain
  unchanged with content=metadata"), and
* a patch in the ValueOnly format comes back in the normal view,
* a rejected request has no effect, since Part 2 states that "the server is always
  consistent after each operation",
* the progress of an asynchronous request moves only forward, and a finished request
  keeps its outcome, and
* once an asynchronous write, such as a bulk operation or an asynchronous upload of
  a package, tells its outcome, the server keeps what a successful write changed,
  while a failed write left the server as it was before the write was submitted
  (see :py:mod:`aas_testing_client3_2._progress`).

The module :py:mod:`aas_testing_client3_2.sequential.interrupted` drops
the connection in the middle of a request, and checks that the server keeps either
the old or the complete new resource.

These contracts send additional requests to the server, and they hold only if
nobody else changes the server during a call. Do not call the functions from
several threads, nor test a server which others use; use
:py:mod:`aas_testing_client3_2.concurrent` instead.
"""

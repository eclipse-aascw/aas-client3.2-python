# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test a server from several threads at once.

The modules mirror the modules of :py:mod:`aas_testing_client3_2` with the same
function names and signatures, and check the same contracts of each single call,
which hold also when the calls overlap. The snapshots of
:py:mod:`aas_testing_client3_2.sequential` do not hold here, since another
thread may change the resource between the snapshot and the call.

Instead, give the server a transport which carries a
:py:class:`aas_testing_client3_2.concurrent.history.History`. The history records
the writes of whole resources, and checks every read of such a resource against
them: the server must never give a value which nobody wrote, and, by default,
must behave like a regular register (see
:py:mod:`aas_testing_client3_2.concurrent.history`).
"""

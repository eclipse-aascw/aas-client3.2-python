# How to Build the Documentation

The documentation is written in reStructuredText in `docs/source`, and built with [Sphinx].
It consists of:

* the introduction and the getting started (`docs/source/getting_started`),
* the API reference (`docs/source/api`), generated from the docstrings of the modules,
* the design, the contributing guide and the changelog.

[Sphinx]: https://www.sphinx-doc.org/

## Set Up the Environment

We keep the documentation dependencies in a separate virtual environment so that they do not mix with the development dependencies.

Change to the root of the repository.

Create and activate the virtual environment for the documentation (Python 3.11 or newer, as required by Sphinx):

```
python3 -m venv .venv-docs
source .venv-docs/bin/activate
```

On Windows, activate it with `.venv-docs\Scripts\activate` instead.

Install the client with the extra `requests`, since the API reference imports the module `requests_transport`, and the documentation requirements:

```
pip3 install --editable .[requests] -r docs/requirements.txt
```

## Build

Build with Sphinx, treating warnings as errors as the continuous integration does:

```
sphinx-build -W --keep-going docs/source docs/build
```

The documentation is in the `docs/build` directory; open `docs/build/index.html` in your browser.

Sphinx rebuilds only the pages which changed.
If a page does not pick up a change, for example, of a docstring, delete `docs/build` and build anew.

## Watch

While you write, let [sphinx-autobuild] rebuild the documentation on every change, and reload the page in your browser:

```
sphinx-autobuild docs/source docs/build --watch aas_client3_2
```

Open http://127.0.0.1:8000 in your browser.
The option `--watch aas_client3_2` rebuilds also on the changes of the docstrings.

[sphinx-autobuild]: https://pypi.org/project/sphinx-autobuild/

## Test

Test the examples in the documentation with the `doctest` builder:

```
sphinx-build docs/source docs/build-doctest -b doctest
```

The examples of the getting started are not doctests, since they need servers.
They are checked by the tests of the client, in the development environment (see the contributing guide):

* `dev/tests/test_docs.py` checks that the examples compile and refer only to what the modules of the client have, that the API reference has exactly one page per public module, and that the getting started has a chapter for every API module, and
* `dev/live_tests/test_getting_started.py` runs all the examples, in the order of the pages, against the servers of the live tests.

Hence, when you add a public module to the client, add its page to `docs/source/api`, list it in `docs/source/api/index.rst`, and, if it implements an API, add its chapter to `docs/source/getting_started/modules`.
If an example can not run against the servers of the live tests, put the comment `.. skip-live-test: <reason>` right before its `code-block`.

## Publish

The workflow `.github/workflows/publish-to-gh-pages.yml` builds the documentation of the branch `main` on every push to it, and publishes it to GitHub Pages.
You can also start it by hand in the tab "Actions" of the repository.
The workflow `.github/workflows/build-test-docs.yml` builds and tests the documentation on every push and pull request, without publishing it.

The repository needs to publish its Pages from GitHub Actions: in the settings of the repository, under "Pages", "Build and deployment", set the "Source" to "GitHub Actions".

## Custom Fields

The docstrings state the operations of the specification which a function implements with the custom field `:implements <operation ID>: ``<METHOD> <path>```.
The function `setup` in `docs/source/conf.py` registers this field so that Sphinx renders the operations grouped under the label "Implements", like the parameters.
See the section "Operations in the Docstrings" in `docs/source/design.rst` for the exact format.

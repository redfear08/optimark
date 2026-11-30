# Installation

## Runtime support

Optimark declares and tests Python 3.10 through 3.12. It currently supports Spark 3.5.x and requires the installed PySpark package to match the runtime's exact patch version. Spark 3.5 supports Java 8 update 371 or later, Java 11, or Java 17. Optimark checks these versions when attaching to a classic PySpark session.

## Install from a package

When Optimark has been published to your package index:

```bash
python -m pip install "optimark-sdk[spark]"
```

The `spark` extra installs PySpark. If your cluster supplies Spark/PySpark, install the SDK core without the extra and use the cluster's matching PySpark distribution:

```bash
python -m pip install optimark-sdk
```

## Install from source

```bash
git clone https://github.com/redfear08/optimark.git
cd optimark
python -m venv .venv
# Activate .venv using the command for your shell.
python -m pip install --upgrade pip
python -m pip install -e ".[dev,spark]"
```

For an SDK-only environment without local Spark integration, use `python -m pip install -e ".[dev]"`.

## Verify the install

```bash
python -c "import optimark; print(optimark.__version__)"
python -m pytest -q
```

To exercise the local Spark integration test, install the `spark` extra and use a supported Java runtime.

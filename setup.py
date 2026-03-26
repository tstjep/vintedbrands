"""Minimal setup.py so the package is pip-installable with `pip install -e .`"""
from setuptools import setup, find_packages

setup(
    name="vintedbrands",
    version="0.1.0",
    package_dir={"": "src"},
    packages=find_packages("src"),
    include_package_data=True,
    package_data={"vintedbrands": ["templates/*.html"]},
    install_requires=[
        "typer>=0.12",
        "httpx>=0.27",
        "pydantic-settings>=2.0",
        "jinja2>=3.1",
    ],
    entry_points={
        "console_scripts": [
            "vintedbrands=vintedbrands.cli:app",
        ],
    },
)

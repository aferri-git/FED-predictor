from setuptools import setup, find_packages

setup(
    name="fedpredictor", # the package name pip will register
    version="2.0",  #1.x was the bootcamp version, at the tag bootcamp-v1
    packages=find_packages(), # find every folder that has an __init__.py
)
from setuptools import setup, find_packages

setup(
    name="task-automator",
    version="1.0.0",
    description="A lightweight Python framework for task automation with scheduling",
    author="Tesla Shan",
    packages=find_packages(),
    install_requires=[
        "croniter>=1.3.0",
        "schedule>=1.2.0",
        "psutil>=5.9.0",
    ],
    python_requires=">=3.8",
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)
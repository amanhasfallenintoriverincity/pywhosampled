from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="pywhosampled",
    version="1.0.0",
    author="amanhasfallenintoriverincity",
    description="A Python library for fetching song sample, cover, and remix information from WhoSampled.com",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/amanhasfallenintoriverincity/pywhosampled",
    packages=find_packages(exclude=["tests", "examples"]),
    install_requires=[
        "cloudscraper>=1.2.71",
        "beautifulsoup4>=4.6.0",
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
        "Programming Language :: Python :: 3.12",
        "Topic :: Multimedia :: Sound/Audio",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    keywords="whosampled samples music covers remixes scraper api",
)
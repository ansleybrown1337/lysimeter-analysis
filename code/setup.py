from setuptools import setup, find_packages
import os

# Function to read the version from the package __init__.py
def get_version(package_name):
    init_py = os.path.join(os.path.dirname(__file__), package_name, '__init__.py')
    with open(init_py, 'r') as f:
        for line in f:
            if line.startswith('__version__'):
                delim = '"' if '"' in line else "'"
                return line.split(delim)[1]
    raise RuntimeError("Unable to find version string.")

setup(
    name='lysimeter-analysis',
    version=get_version('lysimeter_analysis'),  # Dynamically fetch the version
    packages=find_packages(),
    install_requires=[
        'pandas>=2.0',
        'scipy>=1.9',
        'plotly>=4.0.0',
        'numpy>=1.18.0',
        'pyfao56>=1.0.0',
        'colorama>=0.4.0',
    ],
    extras_require={'app': ['streamlit>=1.51']},
    entry_points={
        'console_scripts': [
            'run_analysis=lysimeter_analysis.run_analysis:main'
        ]
    },
    author='A.J. Brown',
    author_email='Ansley.Brown@colostate.edu',
    description='A package for lysimeter data processing and analysis.',
    url='https://github.com/ansleybrown1337/lysimeter-analysis',
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: Science/Research',
        'License :: OSI Approved :: MIT License',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.10',
        'Topic :: Scientific/Engineering :: Hydrology'
    ],
    python_requires='>=3.9',
)

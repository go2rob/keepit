from setuptools import setup, find_packages

setup(
    name='keepit',
    version='0.1.0',
    package_dir={'': 'src'},
    packages=find_packages(where='src'),
    include_package_data=True,
    install_requires=[
        'click',
        'questionary',
        'pyperclip',
        'platformdirs',
    ],
    entry_points={
        'console_scripts': [
            'keepit = keepit.main:cli',
        ],
    },
    author='Robinson',
    author_email='robmail1996@gmail.com',
    description='A cross-platform CLI to build your knowledge base like a developer\'s notebook. Interactively save files, piped data, and snippets with Git integration.',
    long_description=open('README.md').read(),
    long_description_content_type='text/markdown',
    url='https://github.com/go2rob/keepit',
    classifiers=[
        'Programming Language :: Python :: 3',
        'License :: OSI Approved :: MIT License',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.6',
)
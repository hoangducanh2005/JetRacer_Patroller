# Used by catkin (catkin_python_setup). Don't run it by hand.
from distutils.core import setup

from catkin_pkg.python_setup import generate_distutils_setup

setup(**generate_distutils_setup(packages=["patroller_patrol"], package_dir={"": "src"}))

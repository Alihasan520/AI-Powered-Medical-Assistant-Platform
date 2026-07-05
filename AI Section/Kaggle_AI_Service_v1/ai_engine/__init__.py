"""AI Doctor Helper engine package.

Heavy modules such as model loading and X-ray analysis should be imported from
specific files to avoid unnecessary dependency loading during patient intake.
"""

from .config import DISCLAIMER, ModelConfig

__all__ = ["DISCLAIMER", "ModelConfig"]

"""Configuration directory of the data (raw_data.ini).

Same order as openfisca-data-manager 7.8 (decision Q67 b):
``$OPENFISCA_DATA_MANAGER_CONFIG_DIR`` > ``$XDG_CONFIG_HOME/openfisca-data-manager`` > legacy
``$XDG_CONFIG_HOME/openfisca-survey-manager`` (fallback, with a DeprecationWarning). If none exists, the new one.
"""

import os
import warnings
from pathlib import Path

NEW = "openfisca-data-manager"
LEGACY = "openfisca-survey-manager"


def config_directory() -> Path:
    explicit = os.environ.get("OPENFISCA_DATA_MANAGER_CONFIG_DIR")
    if explicit:
        return Path(explicit)
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    if (base / NEW).is_dir():
        return base / NEW
    if (base / LEGACY).is_dir():
        warnings.warn(
            f"configuration directory {base / LEGACY}: legacy name, use {base / NEW} "
            "(openfisca-data-manager migrate-config-directory)",
            DeprecationWarning,
            stacklevel=2,
        )
        return base / LEGACY
    return base / NEW

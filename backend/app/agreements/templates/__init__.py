"""Agreement templates. One file per agreement type; `registry.py` lists them."""

from app.agreements.templates.base import Clause, Field, Section, Template
from app.agreements.templates.registry import all_templates, get_template

__all__ = ["Clause", "Field", "Section", "Template", "all_templates", "get_template"]

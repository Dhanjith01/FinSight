"""Interface for the PDF conversion layer.

Concrete converters (PDF to text, markdown, images, ...) implement this
contract. This module defines only the interface; no output or model classes
are declared here.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

__all__ = ["BasePdfConverter"]


class BasePdfConverter(ABC):
    """Contract every PDF converter implementation must satisfy."""

    @abstractmethod
    def convert_pdf(self, pdf_path: str, output_dir: str) -> str:
        """Convert a single PDF file and write the result to ``output_dir``.

        Args:
            pdf_path: Path to the PDF file to convert.
            output_dir: Directory where converted output is written.

        Returns:
            Path to the generated output file.
        """

    @abstractmethod
    def convert_directory(self, input_dir: str, output_dir: str) -> list[str]:
        """Convert every PDF found in ``input_dir`` into ``output_dir``.

        Args:
            input_dir: Directory to scan for PDF files.
            output_dir: Directory where converted output is written.

        Returns:
            Paths to all generated output files.
        """

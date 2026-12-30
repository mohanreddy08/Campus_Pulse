"""Optional synthetic dataset generation script (placeholder).

IMPORTANT: Existing synthetic datasets in ``data/raw/`` (``sales.csv``,
``feedback.csv``, ``menu.json``) must be preserved and must NOT be regenerated
or overwritten as part of Phase 2.

Responsibilities (if ever needed in a future phase):
- Reproducibly generate synthetic Campus Pulse practice data with a fixed
  random seed into a separate staging folder or only when explicitly requested
  with a safety confirmation flag.

Phase 2 status: Script scaffold only (no dataset generation logic).
"""


def main() -> None:
    """Placeholder entry point for synthetic dataset generation."""
    raise NotImplementedError(
        "Dataset generation is disabled. Existing data/raw/ files must be preserved."
    )


if __name__ == "__main__":
    main()

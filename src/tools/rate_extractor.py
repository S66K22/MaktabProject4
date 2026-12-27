"""Standard deliverable entry point; canonical parsers live in project_4.tools."""

from project_4.tools.estjt_rate_extractor import ESTJTParser
from project_4.tools.rate_extractor import TGJUHtmlParser

__all__ = ["ESTJTParser", "TGJUHtmlParser"]

if __name__ == "__main__":
    from project_4.evaluation.rate_evidence import main

    main()

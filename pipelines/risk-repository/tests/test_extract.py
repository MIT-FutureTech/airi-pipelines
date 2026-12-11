from collections.abc import Sequence

from risk_repository.extract import ExtractionResult, extract_risks
from toolbox.llm import Message, PdfFile
from toolbox.llm.stub import StubLLMClient


def _no_risks(_messages: Sequence[Message]) -> ExtractionResult:
    return ExtractionResult(risks=[])


class TestExtractRisks:
    async def test_attaches_the_document_to_the_request(self) -> None:
        client = StubLLMClient(_no_risks)
        document = PdfFile(filename="paper.pdf", content=b"%PDF-1.7")

        await extract_risks(client, document)

        [[_system, user]] = client.messages
        assert user.files == (document,)

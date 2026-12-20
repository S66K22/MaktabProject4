from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def split_notice_documents(documents: list[Document]) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        separators=["\n\n", "\n", ".", " ", ""],
        chunk_size=1000,
        chunk_overlap=100,
        add_start_index=True,
    )

    return splitter.split_documents(documents)

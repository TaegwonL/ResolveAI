# Third-party notices

The table records the direct dependencies and principal embedding components in the locally tested environment on December 4, 2026. Versions and license declarations came from the installed distribution metadata, checked against the upstream model and package sources where applicable. Retain the license texts and notices when redistributing component files. This document does not assign a license to ResolveAI source or project-authored fixtures.

| Component | Installed version or source | License | Role |
| --- | --- | --- | --- |
| [FastAPI](https://pypi.org/project/fastapi/) | 0.165.0 | MIT | API and routing |
| [Starlette](https://pypi.org/project/starlette/) | 1.10.0 | BSD-3-Clause | ASGI and file serving |
| [Uvicorn](https://pypi.org/project/uvicorn/) | 0.55.0 | BSD-3-Clause | Loopback ASGI server |
| [SQLAlchemy](https://pypi.org/project/SQLAlchemy/) | 2.0.58 | MIT | SQLite persistence and transactions |
| [Pydantic](https://pypi.org/project/pydantic/) | 2.14.4 | MIT | Input and structured output validation |
| [ChromaDB](https://pypi.org/project/chromadb/) | 1.5.9 | Apache-2.0 | Embedded local vector store |
| [AnyIO](https://pypi.org/project/anyio/) | 4.16.0 | MIT | Async primitives |
| [HTTPX](https://pypi.org/project/httpx/) | 0.29.0 | BSD-3-Clause | Optional LLM transport and ASGI tests |
| [pytest](https://pypi.org/project/pytest/) | 9.2.0 | MIT | Automated tests |
| [ONNX Runtime](https://pypi.org/project/onnxruntime/) | 1.32.0 | MIT | CPU inference for local embeddings |
| [Hugging Face Tokenizers](https://pypi.org/project/tokenizers/) | 0.23.3 | Apache-2.0 | Local tokenizer |
| [NumPy](https://pypi.org/project/numpy/) | 2.5.5 | BSD-3-Clause with bundled notices for 0BSD, MIT, Zlib, and CC0-1.0 materials | Array operations |
| [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | `sentence-transformers/all-MiniLM-L6-v2` | Apache-2.0 | Local text embeddings |
| [Chroma ONNX packaging](https://github.com/chroma-core/onnx-embedding) | CPU archive with SHA-256 `913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3` | Apache-2.0 upstream model and packaging repository | Local converted weights and tokenizer artifacts |

The workspace uses native HTML, CSS, JavaScript, system fonts, and project-authored SVG icons and favicon. The FastAPI developer reference uses the framework's Swagger UI assets. The main workspace does not load a frontend or icon CDN. Python and SQLite are supplied by the local environment and are not vendored.

The demos, policies, question sets, and proposed labels are synthetic project materials authored with Codex assistance. No third-party customer dataset was imported and no personally identifiable customer data was used. The model card documents upstream training sources. The separately packaged evaluation fixtures are outside this source repository.

OpenAI Chat Completions is an optional service under its provider terms. No proprietary model weights or SDK are included. The reported Demo results used local rules, templates, and MiniLM. [Provider notes](LLM_PROVIDER.md)

Keep cached model weights, virtual environments, local DBs, and review outputs outside the shipped source. See the [security review](SECURITY_REVIEW.md) for the dependency advisory status.

## Project license

The owner licenses ResolveAI's project-owned source and accompanying documentation under the MIT License and retains the copyright notice “Copyright (c) 2026 Taegwon Lee.” Third-party components retain their own license and copyright terms, including the terms below for MiniLM assets. [ResolveAI LICENSE](LICENSE)

The MiniLM upstream model and Chroma ONNX packaging repository declare Apache-2.0. Use the pinned Chroma archive separately for local setup. If redistributing the archive or modified artifacts later, verify the exact artifact notices, include a copy of the Apache license, preserve applicable attribution, include relevant NOTICE text where supplied, and mark modified files. The V1 release excludes model weights and tokenizer files. [Model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [ONNX packaging](https://github.com/chroma-core/onnx-embedding) · [Apache-2.0 redistribution conditions](https://www.apache.org/licenses/LICENSE-2.0)

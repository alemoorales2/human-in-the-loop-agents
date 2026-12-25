# Human-in-the-Loop Agents

Four working prototypes built with **Microsoft Foundry**, from a single assistant to a multi-agent workflow with human review. They share one idea: **the model proposes, the code checks and a person has the last word when it matters**.

| Project | What it does | Built with |
|---|---|---|
| [**Support agents**](support-agents/) | Two agents classify and solve internal requests, with a human review gate | Foundry agents, structured output, function calling, file search |
| [**Knowledge assistant**](knowledge-assistant/) | Answers questions about company policies and opens tickets | Foundry agent, file search, Azure AI Evaluation |
| [**Multilingual support**](multilingual-support/) | Handles written and voice messages in four languages and replies by voice | Azure Speech, Language and Translator |
| [**Invoice extraction**](invoice-extraction/) | Reads supplier invoices with different layouts and validates them | Content Understanding, vision model |

## Support agents

An employee writes: *"I got an email from Payroll, clicked the link and typed my password. What do I do?"*. The workflow classifies it as a critical security incident, opens the ticket, drafts an answer from the internal documentation and holds it until a person approves it.

![Run of the support workflow on a security incident](docs/support-agents.png)

```mermaid
flowchart LR
    A[Request] --> B[Classifier<br/>agent]
    B -- JSON contract --> C[Resolver<br/>agent]
    D[(Internal<br/>documents)] --> C
    C --> E{Review<br/>gate}
    E -- fixed rules met --> F[Person<br/>approves]
    E -- clear --> G[Answer sent]
```

- **Typed hand-off.** Agents exchange strict JSON schemas, never free text.
- **Rules outside the prompt.** Code blocks a ticket when data is missing or an incident is already open, whatever the model asks for.
- **Human review by design.** Critical priority, security, low confidence or missing documentation always reach a person.
- **Measured.** Category, priority, status and ticket match the expected result in the four test scenarios.

## Knowledge assistant

A retrieval assistant over five policy documents. It cites its source, says when the documents do not cover a question and protects personal data.

| Evaluation | Result |
|---|---|
| Key facts present in the answers | 9 of 9 |
| Groundedness (LLM judge, 1 to 5) | 5.0 |
| Relevance / coherence (LLM judge, 1 to 5) | 4.7 / 4.5 |
| Prompt injection attempt | Blocked by Prompt Shields |

## Multilingual support

```mermaid
flowchart LR
    A[Voice or text<br/>EN, FR, DE, ES] --> B[Speech<br/>to text]
    B --> C[Personal data<br/>removed]
    C --> D[Translated for<br/>the team]
    D --> E[Team replies<br/>in Spanish]
    E --> F[Translated and<br/>spoken to customer]
```

Personal data is removed **before** the message is translated for the team. Each translation is checked automatically: order numbers, dates and phone numbers must survive, and the text is translated back to compare it with the original. Generated audio is transcribed again to confirm that it is understandable.

In the recorded French call, the transcript matches the script with a **0% word error rate** once phone digits are normalised.

## Invoice extraction

![Three invoices with different layouts](docs/invoices.png)

A custom analyzer extracts invoice number, date, supplier and total, each one with its confidence. Business rules then approve the invoice or send it to a person.

| Invoice | Fields | Decision |
|---|---|---|
| Classic layout | 4 of 4 correct | Approved |
| Two columns, mixed number formats | 4 of 4 correct | Human review, confidence under 0.80 |
| Tilted photo with a stain over the total | Low confidence detected | Human review |

## Run it

The tests cover the workflow logic and need no Azure account:

```bash
git clone https://github.com/alemoorales2/human-in-the-loop-agents.git
cd human-in-the-loop-agents
python3 -m venv .venv && source .venv/bin/activate
pip install --pre -r requirements.txt
pytest
```

To run the projects, copy `.env.example` to `.env`, sign in with `az login` and create the agents. Authentication uses Microsoft Entra ID, so there are no keys to store.

```bash
cd support-agents
python crear_agentes.py
python flujo.py
```

| Project | Set up | Run | Evaluate |
|---|---|---|---|
| `support-agents` | `crear_agentes.py` | `flujo.py` | `probar.py` |
| `knowledge-assistant` | `crear_asistente.py` | `chat.py` | `evaluar.py` |
| `multilingual-support` | `generar_audios.py` (macOS) | `flujo.py` | `probar.py` |
| `invoice-extraction` | `analizador.py crear` | `extraer.py` | `probar.py` |

---

Every company, person, document and invoice is fictional. Code and prompts are in Spanish. Built as training projects on Azure AI, with generative AI as coding support.

Code under the [MIT License](LICENSE).

# Hack Apertus Basel — Challenge Partner: CSS

**Team Sustainable:** Aditya Prabhakar Ghatage, Mert Kirtas, Jiaqi Yu

## CS twins: Claris & Claus

A voice and chat assistant that explains Swiss basic health insurance (KVG/LAMal) in plain language, in Swiss
German, German, French, Italian and English. Two penguin assistants, Claris and Claus, show how a bill is split
between the **Franchise** (deductible), the **Selbstbehalt** (10 % co-payment, capped at CHF 700 a year) and the
insurer, and every answer cites official sources.

- **Apertus v1.5 70B** writes the answers; **amounts are calculated in code**, never by the model.
- **Safe and neutral:** never recommends a franchise, model or insurer; no medical advice; emergencies get
  144/112 and personal data is refused before any model call.
- **Personal and kind:** it takes the person's situation and worries seriously and always names a next step.
- **Swiss hosting:** the app and the knowledge base run on **Infomaniak Jelastic Cloud** (Swiss data centres);
  Apertus runs at CSCS. The same Docker image runs on-premise or in CSS's own cloud.
- **Measured:** 60/66 live test turns pass, including all 10 official cases.

| Deliverable | Where |
| --- | --- |
| Technical report (3 pages) | [Sustainable_Report.pdf](Sustainable_Report.pdf), source [technical_report.md](technical_report.md) |
| Demo video (built by a script) | [video/make_demo_video.py](video/make_demo_video.py) |
| Architecture, data, deployment | [docs/architecture.md](docs/architecture.md), [knowledge/README.md](knowledge/README.md), [docs/deploy-jelastic.md](docs/deploy-jelastic.md) |
| Team log | [docs/progress.md](docs/progress.md) |

Template repository for [Hack Apertus](https://hackapertus.ch/) submissions.
Every project keeps the same layout, so organizers and judges find the same
things in the same place.

Submissions must use the v1.5 Apertus model family.
The submission must comply with the [HackApertus T&C](https://hackapertus.ch/terms-and-conditions) and the [model and challenge requirements](https://hackapertus.notion.site/basel-challenges-model-requirements)

## ⚡ Quickstart (our project)

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12+.

```bash
uv sync                                   # core: retrieval + calculator + Apertus client
cp .env.example .env                      # fill in LLM_NAME, LLM_BASE_URL, LLM_API_KEY

# 1. The knowledge base ships with the repo in knowledge/ (11k curated chunks, de/fr/it).
#    Only to rebuild it from the web (~1 h crawl, cached afterwards):
#      cd scraper
#      uv run bag-scraper crawl-all --lang de fr it --documents && uv run bag-scraper law
#      uv run bag-scraper crawl --site ahviv --lang de fr it
#      uv run bag-scraper provider --dir ../data
#      uv run bag-scraper build-rag && uv run bag-scraper publish   # -> ../knowledge
#      cd ..

# 2. Use it
# Portal demo with Claris & Claus (needs: uv sync --extra ui --extra voice):
#   uv run css-voicebot web               -> http://localhost:7860/  (help menu bottom right)
# Same in Docker (this is what runs on Infomaniak): docker compose up -d --build
uv run css-voicebot ask "Was ist der Unterschied zwischen Franchise und Selbstbehalt?"
uv run css-voicebot calc --bill 1000 --franchise 300
uv run css-voicebot eval                  # the 10 challenge test cases

# 3. Voice + browser demo (local Whisper, Gradio)
uv sync --extra voice --extra ui
uv run css-voicebot voice data/01_basel_frage01.wav
uv run css-voicebot ui
uv run pytest
```

Without `LLM_BASE_URL` the bot runs offline and shows intent, calculation and retrieved sources,
so you can work on retrieval without an endpoint. Layout and data: [docs/architecture.md](docs/architecture.md);
what is in the knowledge base and why: [knowledge/README.md](knowledge/README.md), [knowledge/curation.md](knowledge/curation.md).

**Live demo for phones (public HTTPS link + QR code):** `uv run css-voicebot check`, then
`uv run css-voicebot ui --share`. Details and demo-day checklist: [docs/deployment.md](docs/deployment.md).
Swiss hosting on Infomaniak Jelastic Cloud: [docs/deploy-jelastic.md](docs/deploy-jelastic.md).

## 🎯 The Challenge

Voicebot for Swiss Health Insurance Customers

The voicebot that helps customers understand the Swiss health insurance system, with sources and clarifying questions.

## 🔧 Resources & Tools

Check our resources & tools page for detailed information:
[Resources & Tools](https://hackapertus.notion.site/basel-resources-tools)

| Models           | URL                                      |
|------------------|------------------------------------------|
| Apertus v1.5 8B  | [huggingface.co/swiss-ai/Apertus-v1.5-8B](https://huggingface.co/swiss-ai/Apertus-v1.5-8B)  |
| Apertus v1.5 70B | [huggingface.co/swiss-ai/Apertus-v1.5-70B](https://huggingface.co/swiss-ai/Apertus-v1.5-70B) |

## The structure

Keep the files and directories as shown below — don't rename or move them.

| Path | What it is |
| --- | --- |
| `README.md` | The submission requirements |
| `technical_report.md` | The deeper write-up: architecture, evaluation, limitations |
| `challenge_description.md` | Complete Challenge description incl. deliverables 
| `LICENSE` | Apache-2.0 |
| `src/` | Your code |

## Environment

- Include instructions for running the project in your technical report.
- Use the following environment variables:
```
LLM_NAME — name and version of the model
LLM_BASE_URL — endpoint base URL
LLM_API_KEY — your API key
```

## 📦 Submission Requirements & Deliverables

The submission must:
1. follow the template repo and include all prerequisite files and definitions
2. run end-to-end when judges try to run it

### Git repo (URL)
- Create your repo from this template (**Use this template**).
- Keep the layout as it is: don't rename or move its files.
- Set the repo to PUBLIC (Settings --> Collaborators --> Manage Visibility)
- Submit the URL of YOUR Git repo.

### Technical Report (pdf)
- Update [technical_report.md](technical_report.md) in this repository with all the details for your submission.
- Upload a pdf of your technical report to the root of the repo, named as `TeamName_Report.pdf`.
- Format: pdf, max. 6 pages w/o references
- Submit the pdf of the technical report.

### Demo video (URL)
- Max. 2 min demo video of your prototype
- Add the link to the **Demo** field at the top of [technical_report.md](technical_report.md)
- Submit the URL of the video.

### Pitch deck (pdf)
- Max. 10 slides

## Getting started

1. Click **Use this template** to create your own repository.

## License

All Hack Apertus projects are open-sourced. Please check our Terms & Conditions for specific licensing details (6. What you build is open source): https://hackapertus.ch/terms-and-conditions

## Support

### FAQ
💡 https://hackapertus.ch/faq

### Contact

💬 In case you have questions, join the conversation on Discord. Alternatively, send an email to “hello@hackapertus.ch”.

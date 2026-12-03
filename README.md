# Foundry Story Coder

[![Offline tests](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/ci.yml/badge.svg)](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/ci.yml)

Automatyzacja: **user story z Jiry → zmiany w konkretnym repo → Claude Code lub Codex z modelem w Microsoft Foundry → testy → draft pull request**.

To implementacja startowa dla repozytorium w Pythonie, z adapterami CLI obu agentów. Nie wymaga Jiry do pierwszego uruchomienia: plik `stories/DEMO-1.yaml` zastępuje odpowiedź Jiry. CI nie wywołuje modeli. Wywołania Foundry uruchamia workflow implementacji story, ręcznie albo przez skonfigurowane zdarzenie z Jiry.

Status: **MVP wymagające konfiguracji Foundry**. Testy z zastępczym agentem sprawdzają orkiestrację, a test integracyjny z rzeczywistym deploymentem jest osobnym etapem.

## Podział odpowiedzialności

| Element | Odpowiedzialność |
| --- | --- |
| Jira Cloud | Tytuł, opis, kryteria akceptacji, identyfikator repo |
| GitHub Actions | Pobranie story, uruchomienie pracy, testy, publikacja PR |
| Claude Code / Codex CLI | Czytanie kodu, implementacja, nowe testy, poprawki po błędach |
| Microsoft Foundry | Udostępnienie wdrożonego modelu i rozliczanie jego użycia |
| Recenzent | Ocena spełnienia story oraz decyzja o scaleniu |

```mermaid
flowchart TD
  J["Jira: story i repo"] --> W["GitHub Actions"]
  Y["Plik story do testów"] --> W
  W --> A["Claude Code albo Codex"]
  A <--> F["Model w Microsoft Foundry"]
  A --> T["Testy w kontenerze"]
  T -->|"Błąd, do 2 poprawek"| A
  T -->|"Sukces"| P["Draft pull request"]
```

Agent CLI pracuje w kontenerze na runnerze GitHub. Model obsługuje Foundry. Ten wariant nie tworzy osobnego zasobu w Foundry Agent Service. Nie potrzebuje drugiego modelu do planowania ani drugiego agenta do orkiestracji.

## Pierwsze uruchomienie bez Jiry

1. Użyj tego repozytorium lub skopiuj workflow i automatyzację do wybranego projektu Python.
2. Przykład `stories/DEMO-1.yaml` wskazuje już `JeanneBM/foundry-story-coder`. Dla innego projektu ustaw jego dokładne `OWNER/REPO`. Zgodność jest sprawdzana w kodzie; story nie może wskazać innego celu.
3. W Foundry wdróż wybrany model: Claude dla Claude Code albo model Azure OpenAI obsługujący Responses API dla Codex. W konfiguracji podaj **nazwę deploymentu**, nie dowolną nazwę katalogową.
4. W GitHub → Settings → Secrets and variables → Actions dodaj ustawienia z tabel poniżej.
5. W Settings → Actions → General włącz możliwość tworzenia pull requestów przez GitHub Actions, jeśli jest wyłączona.
6. W Actions uruchom **User story to pull request with Foundry**: `source=fixture`, `story=stories/DEMO-1.yaml`, `engine=claude` albo `codex`. Uruchamiaj z domyślnej gałęzi.

Przykładowa story dodaje rabat procentowy do `src/shop.py`. Celowo pozostawiono bazową funkcję bez rabatu, aby pierwsze uruchomienie miało rzeczywistą zmianę do wykonania.

### Sekrety GitHub

| Nazwa | Wartość |
| --- | --- |
| `FOUNDRY_API_KEY` | Klucz zasobu Foundry/Azure OpenAI obsługującego wybranego agenta |
| `JIRA_EMAIL` | E-mail konta technicznego Jira, dopiero przy podłączaniu Jiry |
| `JIRA_API_TOKEN` | Token API tego konta, dopiero przy podłączaniu Jiry |

Obie ścieżki korzystają z jednego sekretu `FOUNDRY_API_KEY`. Jeżeli modele są w różnych zasobach z różnymi kluczami, rozdziel ten sekret per silnik przed przełączaniem między nimi. Klucz modelu jest dostępny dla procesu agenta, więc używaj dedykowanego zasobu i zaufanych story.

### Zmienne GitHub

| Nazwa | Claude Code | Codex |
| --- | --- | --- |
| `FOUNDRY_RESOURCE` | Sama nazwa zasobu, np. `my-foundry` | Nieużywana |
| `FOUNDRY_CLAUDE_DEPLOYMENT` | Nazwa wdrożenia Claude | Nieużywana |
| `FOUNDRY_OPENAI_BASE_URL` | Nieużywana | `https://RESOURCE.openai.azure.com/openai/v1` |
| `FOUNDRY_CODEX_DEPLOYMENT` | Nieużywana | Nazwa deploymentu zgodnego z Codex i Responses API |

Dla Claude ustawiane są `CLAUDE_CODE_USE_FOUNDRY=1` oraz zmienne modelu i uwierzytelniania Foundry. Dla Codex przekazywany jest provider `azure`, `wire_api="responses"` i endpoint Azure. Nie ma połączenia do płatnego API Anthropic ani API OpenAI jako alternatywnej ścieżki.

Model Claude musi być dostępny dla regionu i typu subskrypcji. Dostępność wdrożenia oraz limity sprawdź w swoim Foundry. Nie zakładamy, że wcześniejsze deploymenty używane w innych projektach już tu istnieją.

## Podłączenie Jiry Cloud

Adapter jest zaimplementowany przez REST `GET /rest/api/3/issue/{key}`. Obsługuje opis w Atlassian Document Format. Odczytuje dane, bez zmieniania statusów i komentowania zgłoszeń.

Utwórz dwa pola tekstowe:

| Pole w Jira | Przykład | Zmienna GitHub z ID pola |
| --- | --- | --- |
| GitHub repository | `JeanneBM/example` | `JIRA_REPOSITORY_FIELD=customfield_12345` |
| Acceptance criteria | Jeden sprawdzalny warunek w każdym wierszu | `JIRA_ACCEPTANCE_FIELD=customfield_12346` |

Dodaj `JIRA_BASE_URL=https://YOUR_TENANT.atlassian.net` i sekrety konta technicznego. Konto musi mieć prawo czytać dane story. To adapter Jira Cloud; Jira Data Center może wymagać innego uwierzytelniania i API.

Najpierw można wywołać workflow ręcznie: `source=jira`, `story=APP-123`.

Docelowo skonfiguruj regułę Jira Automation: przejście story do ustalonego statusu gotowości → Send web request:

```text
POST https://api.github.com/repos/OWNER/REPO/dispatches
Authorization: Bearer <token GitHub przechowywany jako sekret reguły>
Accept: application/vnd.github+json
Content-Type: application/json
```

```json
{
  "event_type": "jira-story-ready",
  "client_payload": {"story_key": "{{issue.key}}"}
}
```

Do wywołania użyj tokenu GitHub App lub tokenu ograniczonego do właściwego repo z uprawnieniami wymaganymi dla repository dispatch. Webhook nie przenosi promptu ani poświadczeń Foundry: workflow pobiera aktualną treść ze wskazanego zgłoszenia. Automatyczny dispatch używa zmiennej GitHub `STORY_CODING_ENGINE=claude` albo `codex` (domyślnie `claude`); ręczny workflow pozwala wybrać oba silniki.

Dla wielu repozytoriów instalujesz workflow w każdym z nich i kierujesz regułę do repo z pola story. Wersja startowa obsługuje jedno docelowe repo na uruchomienie; nie zawiera centralnego routera do wielu projektów.

## Przebieg i granice MVP

- Najpierw muszą przejść istniejące testy. Błąd bazowy zatrzymuje pracę przed wywołaniem modelu.
- Pierwsza implementacja i maksymalnie dwie poprawki na podstawie wyników testów. Każda sesja ma limit 8 minut; Claude dodatkowo 20 tur. To limity pracy, a nie twardy limit kosztu w PLN.
- Zmiany tylko w plikach `.py` w `src/` i `tests/`. Istniejące testy pozostają bez zmian; wymagany jest nowy plik testowy. Usuwanie plików jest zablokowane.
- Kodowanie odbywa się w kontenerze bez tokenu GitHub, tokenu Jiry, danych logowania użytkownika i dostępu do socketa Docker. Claude ma tylko narzędzia plikowe. Codex używa sandboxa `workspace-write`; błąd jego uruchomienia zatrzymuje pracę, bez przełączania na tryb bez sandboxa.
- Testy uruchamia osobny kontener bez sieci, poświadczeń i zapisu do kodu. Pusty zestaw testów i pominięte testy nie przechodzą bramki.
- Osobny job z prawem zapisu ponownie sprawdza pakiet zmian i zgodność z commitem bazowym. Publikuje nową gałąź i draft PR. W tym jobie wygenerowany kod nie jest wykonywany.
- PR nie jest automatycznie scalany ani wdrażany. Zielone testy nie stanowią niezależnego potwierdzenia wszystkich kryteriów biznesowych.

Pakiet jest ograniczony do niewielkich projektów Python używających standardowego `unittest`, bez instalowania zależności aplikacji. Inny stos wymaga zaufanego obrazu testowego, runnera i dostosowania listy dozwolonych plików. Nie wystarczy zmienić nazwy modelu.

Każde udane uruchomienie tworzy osobny PR. Unikaj ponownego zlecania tej samej story, gdy poprzedni PR jest otwarty. Workflow serializuje pracę w repo; GitHub concurrency nie jest trwałą kolejką dowolnie wielu zdarzeń.

PR utworzony przez `GITHUB_TOKEN` może nie uruchomić zwykłych workflow na zdarzeniach PR/push. Testy kandydata wykonuje już job implementacji. Jeżeli wymagane są odrębne kontrole branch protection, użyj tokenu GitHub App do publikacji i skonfiguruj wymagane kontrole.

Obrazy bazowe i akcje korzystają z tagów; przed użyciem w środowisku firmowym przypnij je do zatwierdzonych digestów/SHA. Wersje CLI są jawnie przypięte w `automation/Dockerfile`. Pierwszy test integracyjny musi zweryfikować ich działanie z konkretnym deploymentem i sandboxem runnera.

## Sprawdzenie lokalne bez kosztów modelu

```bash
python -m pip install -r automation/requirements.txt
python -m unittest discover -s automation_tests -v
python -m unittest discover -s tests -v
GITHUB_REPOSITORY=JeanneBM/foundry-story-coder \
  python automation/story_coder.py validate --story stories/DEMO-1.yaml
```

Testy jednostkowe orkiestracji obejmują mocki CLI, adapter Jiry i kontenerów. Dodatkowy job `container-smoke` buduje obie rzeczywiste aplikacje CLI i sprawdza ich wersje, a następnie przechodzi implementację, testy i zastosowanie pakietu zmian z deterministycznym zastępczym agentem w prawdziwych kontenerach. Żaden z tych testów nie wywołuje modeli, Jiry ani publikacji PR. Wyniki są dostępne w [GitHub Actions](https://github.com/JeanneBM/foundry-story-coder/actions).

## Dokumentacja dostawców

- [Claude Code z Microsoft Foundry](https://code.claude.com/docs/en/microsoft-foundry)
- [Konfiguracja Claude Code w Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/configure-claude-code)
- [Codex z Azure OpenAI w Foundry](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/codex)
- [Opcje CLI Claude Code](https://code.claude.com/docs/en/cli-reference)
- [Jira Cloud: get issue](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/#api-rest-api-3-issue-issueidorkey-get)
- [GitHub: repository dispatch](https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event)

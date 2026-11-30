# Nuvola per Home Assistant

Integrazione **non ufficiale** per [Home Assistant](https://www.home-assistant.io/) che legge dal
registro elettronico **Nuvola** (Madisoft) i dati degli studenti: compiti, voti, assenze, avvisi e
pagamenti, con un dispositivo separato per ogni figlio.

> Progetto indipendente, non affiliato né approvato da Madisoft. Usa lo stesso accesso del sito web
> con le tue credenziali: se Nuvola cambia il portale, l'integrazione può smettere di funzionare.

Questo progetto parte da [ha-nuvola-madisoft](https://github.com/Manu-Nat/ha-nuvola-madisoft) di
Manu-Nat e attinge ad altri progetti della community: vedi [NOTICE.md](NOTICE.md).

## Funzioni

- Accesso con **username e password** Nuvola, con due metodi in automatico:
  1. il login usato dall'app ufficiale, con rinnovo del token ogni 30 minuti senza rifare
     l'accesso completo;
  2. se non funziona, il login del sito web.

  Il metodo che funziona viene ricordato e riprovato per primo.
- **Da 1 a 5 studenti** per account; un dispositivo per ogni studente.
- Sensori per studente: media, ultimo voto, numero voti, assenze, assenze non giustificate, ritardi,
  uscite anticipate, note, notifiche non lette, compiti di oggi e dei prossimi giorni, eventi/avvisi,
  pagamenti da pagare.
- Un sensore binario "compiti presenti oggi" e un calendario "scadenze e compiti".
- Gli studenti scelti si possono cambiare in seguito dalle opzioni dell'integrazione.

## Installazione

### Con HACS (repository personalizzato)

1. HACS → menu a tre puntini → **Repository personalizzati**.
2. Aggiungi `https://github.com/andker87/Home-Assistant-Nuvola` come categoria **Integrazione**.
3. Cerca **Nuvola**, scarica e riavvia Home Assistant.

### Manuale

Copia la cartella `custom_components/nuvola` in `/config/custom_components/nuvola` e riavvia.

### Se usi già ha-nuvola-madisoft o ha-nuvola

Il dominio interno è lo stesso (`nuvola`): rimuovi l'altra integrazione da HACS, installa questa e
riavvia. Le due non possono essere installate contemporaneamente.

## Configurazione

**Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Nuvola**, poi inserisci username e
password. Se l'account ha più studenti, scegli quali aggiungere.

## Esempio di card

L'attributo `elenco` dei sensori "Compiti prossimi giorni" contiene data, materia, descrizione e
docente di ogni compito. Sostituisci gli entity ID con i tuoi:

```yaml
type: markdown
content: >
  {% for s in ['sensor.studente_1_compiti_prossimi_giorni',
               'sensor.studente_2_compiti_prossimi_giorni'] %}
  ### {{ state_attr(s, 'friendly_name') | replace(' Compiti prossimi giorni','') }}
  {% set items = state_attr(s, 'elenco') or [] %}
  {% if items | count == 0 %}_Nessun compito_{% endif %}
  {% for c in items | sort(attribute='data') %}
  - **{{ as_timestamp(c.data) | timestamp_custom('%a %d/%m') }}** · {{ c.materia }}: {{ c.descrizione }}
  {% endfor %}
  {% endfor %}
```

## Limiti noti

- Non sono supportati la verifica a due passaggi (OTP) né l'accesso con SPID/CIE. Se la tua
  scuola permette sul sito solo SPID/CIE ma ti ha dato anche username e password per l'app,
  il login "app" potrebbe funzionare lo stesso: non è garantito.
- Quando Nuvola chiede di **cambiare la password** (scadenza periodica) l'accesso si interrompe:
  cambiala sul sito e aggiornala nell'integrazione.
- I sensori "Media" e "Ultimo voto" sono `unknown` finché non ci sono voti nel periodo corrente.

## Risoluzione dei problemi

Per più dettagli nei log, in `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.nuvola: debug
```

Nei log vengono scritti solo host e percorso degli indirizzi, ma **controlla sempre cosa pubblichi**
prima di allegare un log a una segnalazione: può contenere nomi degli studenti.

## Privacy

Le credenziali restano nella configurazione locale di Home Assistant. I dati degli studenti
(nomi, voti, pagamenti) sono dati personali di minorenni: non condividere screenshot o log senza
averli oscurati.

## Sviluppo

I test usano risposte di Nuvola simulate, quindi non servono credenziali:

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest
```

### Pubblicare una nuova versione

1. Aggiorna `version` in `custom_components/nuvola/manifest.json`: `1.2.3` per una versione
   stabile, `1.2.3-beta1` per una beta.
2. Scrivi le note in `.github/release-notes/<versione>.md`.
3. Da **Actions → Release → Run workflow** indica la versione. Il workflow rifà i controlli,
   crea il tag e la release; le beta diventano pre-release, visibili in HACS solo a chi ha
   attivato le versioni beta.

## Licenza

MIT, vedi [LICENSE](LICENSE).

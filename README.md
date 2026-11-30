# Nuvola per Home Assistant

[![Release](https://img.shields.io/github/v/release/andker87/Home-Assistant-Nuvola?include_prereleases&label=versione)](https://github.com/andker87/Home-Assistant-Nuvola/releases)
[![HACS](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Validazione](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/validate.yml/badge.svg)](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/validate.yml)
[![Test](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/tests.yml/badge.svg)](https://github.com/andker87/Home-Assistant-Nuvola/actions/workflows/tests.yml)

**I compiti dei tuoi figli, sulla dashboard di casa.**

Con il registro elettronico Nuvola, per sapere cosa c'è da fare domani bisogna entrare nel
portale, scegliere un figlio, aprire i compiti, poi tornare indietro e ripetere tutto per l'altro.
Questa integrazione lo fa da sola ogni 10 minuti e porta in Home Assistant compiti, voti, assenze,
avvisi e pagamenti di **ogni figlio**, pronti da mostrare su un tablet, uno smart mirror o una
notifica.

> Integrazione **non ufficiale**, non affiliata né approvata da Madisoft. Usa le stesse
> credenziali con cui accedi a Nuvola.

## Cosa ottieni

Per ogni figlio viene creato un dispositivo con queste entità:

| Entità | Cosa mostra |
|---|---|
| **Compiti oggi** | Numero di compiti con consegna oggi |
| **Compiti prossimi giorni** | Compiti dei prossimi 14 giorni, con l'elenco completo negli attributi |
| **Compiti presenti oggi** | Acceso se oggi c'è almeno un compito, comodo per le automazioni |
| **Scadenze e compiti** | Calendario con un evento per ogni compito |
| **Media** e **Ultimo voto** | Media dei voti (per materia nel periodo in corso, quando disponibile) e ultimo voto ricevuto |
| **Numero voti** | Voti registrati |
| **Assenze**, **Assenze non giustificate**, **Ritardi**, **Uscite anticipate** | Conteggi registrati su Nuvola |
| **Note** | Note registrate dai docenti |
| **Notifiche non lette** | Comunicazioni da leggere su Nuvola |
| **Eventi** | Avvisi ed eventi della classe e dello studente |
| **Pagamenti da pagare** | Contributi e tasse ancora da saldare, con importi e scadenze |

È disponibile anche il servizio `nuvola.refresh`, che aggiorna subito i dati senza aspettare i
10 minuti.

## Installazione

### Con HACS (consigliata)

[![Apri in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=andker87&repository=Home-Assistant-Nuvola&category=integration)

Oppure a mano:

1. In HACS apri il menu ⋮ → **Repository personalizzati**.
2. Aggiungi `https://github.com/andker87/Home-Assistant-Nuvola` con categoria **Integrazione**.
3. Cerca **Nuvola**, scarica e riavvia Home Assistant.

### Senza HACS

Copia la cartella `custom_components/nuvola` in `/config/custom_components/nuvola` e riavvia.

## Configurazione

1. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Nuvola**.
2. Inserisci username e password di Nuvola.
3. Se l'account ha più figli, scegli quali aggiungere (fino a 5).

I figli collegati si possono cambiare in seguito da **Configura** sull'integrazione.

### Come avviene l'accesso

L'integrazione prova due metodi, in automatico:

1. il login usato dall'**app ufficiale** di Nuvola, che permette di rinnovare l'accesso ogni 30
   minuti senza reinserire la password;
2. se non funziona, il login del **sito web**.

Il metodo che funziona viene ricordato e usato per primo le volte successive. Nel log trovi quale
è stato usato: `Accesso a Nuvola riuscito con il login app` oppure `web`.

## Sulla dashboard

L'attributo `elenco` del sensore **Compiti prossimi giorni** contiene data, materia, descrizione
e docente di ogni compito. Questa card mostra i compiti di due figli uno sotto l'altro; sostituisci
gli entity ID con i tuoi, che trovi in **Strumenti per sviluppatori → Stati** cercando "compiti":

```yaml
type: markdown
content: >
  {% for s in ['sensor.studente_1_compiti_prossimi_giorni',
               'sensor.studente_2_compiti_prossimi_giorni'] %}
  ### {{ state_attr(s, 'friendly_name') | replace(' Compiti prossimi giorni','') }}
  {% set items = state_attr(s, 'elenco') or [] %}
  {% if items | count == 0 %}_Nessun compito_ 🎉{% endif %}
  {% for c in items | sort(attribute='data') %}
  - **{{ as_timestamp(c.data) | timestamp_custom('%a %d/%m') }}** · {{ c.materia }}: {{ c.descrizione }}
  {% endfor %}
  {% endfor %}
```

### Un'idea di automazione

Una notifica alle 17 se domani c'è qualcosa da consegnare:

```yaml
alias: Promemoria compiti di domani
triggers:
  - trigger: time
    at: "17:00:00"
actions:
  - variables:
      domani: "{{ (now() + timedelta(days=1)).date() | string }}"
      compiti: >
        {{ (state_attr('sensor.studente_1_compiti_prossimi_giorni', 'elenco') or [])
           | selectattr('data', 'eq', domani) | list }}
  - condition: template
    value_template: "{{ compiti | count > 0 }}"
  - action: notify.notify
    data:
      title: Compiti per domani
      message: >
        {% for c in compiti %}{{ c.materia }}: {{ c.descrizione }}
        {% endfor %}
```

## Domande frequenti

**La mia scuola usa SPID/CIE per entrare nel sito. Funziona?**
L'accesso con SPID/CIE non è supportato. Se però la scuola ti ha dato anche username e password
per l'app di Nuvola, il login "app" potrebbe funzionare lo stesso: non è garantito, ma vale la
pena provare.

**L'integrazione ha smesso di funzionare e dice che il login non riesce.**
Nuvola chiede periodicamente di cambiare la password. Entra sul sito, cambiala, poi rimuovi e
riaggiungi l'integrazione con la nuova password.

**"Media" e "Ultimo voto" sono `unknown`.**
È normale all'inizio di un periodo, finché non ci sono voti.

**Ogni quanto si aggiornano i dati?**
Ogni 10 minuti. Per un aggiornamento immediato usa il servizio `nuvola.refresh`.

**Voglio provare le novità prima degli altri.**
In HACS, sull'integrazione, attiva **Mostra versioni beta**: riceverai anche le versioni di prova
(per esempio `0.3.0b1`).

## Problemi e log

Per avere più dettagli nei log, aggiungi in `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.nuvola: debug
```

Password e token non vengono scritti nei log, e degli indirizzi compaiono solo host e percorso. Prima di allegare un
log a una segnalazione [apri una issue](https://github.com/andker87/Home-Assistant-Nuvola/issues)
e **controlla comunque cosa pubblichi**: può contenere i nomi dei figli.

## Privacy

Le credenziali restano nella configurazione di Home Assistant e vengono inviate solo ai server
di Nuvola (Madisoft). I dati dei figli (nomi, voti, pagamenti) sono dati personali di minorenni:
oscurali prima di condividere screenshot o log.

## Sviluppo

I test usano risposte di Nuvola simulate, quindi non servono credenziali:

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest
```

### Pubblicare una nuova versione

1. Aggiorna `version` in `custom_components/nuvola/manifest.json`: `1.2.3` per una versione
   stabile, `1.2.3b1` per una beta.
2. Aggiungi in `CHANGELOG.md` la sezione `## [1.2.3]` (o `## [1.2.3b1]`) con le novità.
3. Quando la modifica arriva su `main`, la release viene creata in automatico. Le beta diventano
   pre-release: in HACS le vede solo chi ha attivato "Mostra versioni beta".

## Riconoscimenti

Questo progetto è partito dal lavoro di altri sviluppatori della community: i dettagli sono in
[NOTICE.md](NOTICE.md).

## Licenza

MIT, vedi [LICENSE](LICENSE).

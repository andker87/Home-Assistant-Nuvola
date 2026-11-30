# Changelog

Le versioni seguono il [versionamento semantico](https://semver.org/lang/it/).
Ogni sezione qui sotto diventa il testo della release su GitHub. Le versioni beta (es.
`0.3.0b1`) vengono pubblicate come pre-release.

## [0.2.0] - 2026-11-30

### Novità
- **Login da app**: l'accesso usa prima lo stesso metodo dell'app ufficiale di Nuvola. Il token
  viene rinnovato in automatico ogni 30 minuti senza rifare l'accesso completo.
- **Login web come riserva**: se il login da app non funziona, si usa il login del sito. Il metodo
  che funziona viene ricordato e riprovato per primo.
- Messaggi d'errore più chiari: credenziali errate solo se entrambi i metodi le rifiutano, errori
  di rete distinti da quelli di accesso.

### Altro
- Test automatici con risposte di Nuvola simulate.
- Controlli automatici con hassfest, HACS e ruff.

### Aggiornamento
Da HACS scarica l'aggiornamento e riavvia Home Assistant. Nel log trovi quale metodo è stato
usato: "Accesso a Nuvola riuscito con il login app" oppure "web".

## [0.1.0] - 2026-11-30

Prima versione: compiti, voti, assenze, note, avvisi e pagamenti per ogni studente, con sensori,
sensore binario "compiti presenti oggi" e calendario "scadenze e compiti".

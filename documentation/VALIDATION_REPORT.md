# Relatório de validação em produção — BoldUp Finance V0.1.0
Data: 2026-12-15 (UTC) · URL: https://theusrock97-art.github.io/boldup-finance/ (HTTPS forçado) · Navegador: Chromium (Playwright) · Script: `tests/validate_boldup.py` (11 verificações, mesmo resultado local e em produção; todas PASS).

| # | Verificação | Resultado |
|---|---|---|
| – | Integridade: SHA-256 de todos os 36 arquivos servidos = pacote enviado | OK (0 divergências) |
| 1 | App real carrega; sem tela de "inicializando" travada, sem erros de console/página | OK — inicialização infinita resolvida |
| 2 | Banco inicial vazio (0 contas/lançamentos/cartões/metas/dívidas; apenas categorias e operações padrão) | OK |
| 3 | PWA: SW ativo no escopo `/boldup-finance/`, manifest standalone, 35 itens em cache | OK |
| 4 | Demo isolado: banco `…-demo-v1` com dados fictícios; banco real permaneceu com 0 registros | OK |
| 5 | Cálculos (dados fictícios): saldo 7.000→6.800, despesa competência 1.200 (sem contar compra de cartão + pagamento da fatura em dobro), receita 3.000, patrimônio 6.400, resultado de caixa 1.800; parcelas 3×200,00; transferência neutra | OK |
| 6 | Persistência em IndexedDB após recarregar | OK |
| 7 | Backup JSON simples e criptografado (AES-256-GCM, PBKDF2 210k, sem texto em claro); apagar banco → restaurar → dados idênticos; mesclar é idempotente | OK |
| 8 | PIN: salvo só como hash PBKDF2; tela de bloqueio; PIN errado rejeitado; PIN correto libera | OK — **mas PIN não criptografa** (dados legíveis no IndexedDB) |
| 9 | Cofre AES-256-GCM: IndexedDB só com IV+cifra, sem texto em claro; senha errada rejeitada; dados íntegros ao desbloquear | OK |
| 10 | Offline (rede desligada): app abre pelo Service Worker, desbloqueia e mostra dados | OK |
| 11 | Zero requisições a domínios externos; CSP `connect-src 'self'` | OK |

Análise estática: nenhum `XMLHttpRequest`/WebSocket/`sendBeacon`; único `fetch` é o polyfill de modulepreload (same-origin). Nenhum segredo/token no pacote; e-mails `*.exemplo` pertencem aos dados fictícios do modo demo.

## Limitações / ressalvas (sem falha crítica)
- PIN é só bloqueio de interface; proteção real exige o cofre (ver `SECURITY.md`).
- Backup JSON simples não é criptografado (o app avisa).
- Instalação PWA verificada via manifest/SW/ícones e funcionamento offline; o prompt nativo de instalação em Android/Windows físicos não pôde ser exercitado em ambiente headless.
- Tela Extrato monta dois modais idênticos de lançamento (observação cosmética; sem impacto nos dados).
- Release GitHub com anexo não foi criado (upload de assets recusado pela credencial); o pacote original está versionado em `backups/` e a tag `v0.1.0` existe.
- Atualizações futuras preservam dados se origem, caminho e nomes de banco/esquema forem mantidos (`UPDATES_AND_BACKUPS.md`). Migração de esquema entre versões não foi testada (só existe a v1).

**Conclusão:** sem falhas críticas de segurança, armazenamento ou cálculo nos cenários testados. Publicada como **versão de teste**; recomenda-se ativar o cofre e usar dados reais só após seus próprios testes.

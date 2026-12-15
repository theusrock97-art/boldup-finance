# Atualizações preservando dados
- Dados ficam no IndexedDB `boldup-finance-real-v1` (store `boldup_store`), origem `https://theusrock97-art.github.io`. Atualizar os arquivos do site **não apaga** o IndexedDB, desde que a origem, o caminho `/boldup-finance/` e os nomes de banco/versão de esquema (`schemaVersion`) sejam mantidos. Mudanças de esquema devem incluir migração.
- O Service Worker usa cache versionado (`boldup-finance-v0.1.0-<hash>`); caches antigos são removidos na ativação, sem tocar no IndexedDB. Atualizações exibem aviso para aplicar a nova versão.
- **Antes de cada atualização, exporte um backup criptografado.** Não renomeie o repositório nem mude o domínio (mudaria a origem e isolaria os dados).
- O pacote original v0.1.0 está versionado em `backups/boldup-finance-v0.1.0-pages.zip` (SHA-256 em `PACKAGE_SHA256.txt`).

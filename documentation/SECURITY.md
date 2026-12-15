# Segurança e limitações — V0.1.0

## O que protege
- **Cofre criptografado (opcional):** AES-256-GCM, chave via PBKDF2-SHA256 (210.000 iterações), senha forte ≥10 caracteres não numérica. A senha nunca é salva. Com o cofre ativo, o registro no IndexedDB contém apenas IV + texto cifrado (verificado: nenhum dado em claro). Senha errada é rejeitada. **Esquecer a senha = dados irrecuperáveis.**
- **Backup criptografado** (AES-256-GCM + PBKDF2) e backup JSON simples (sem criptografia — guarde com cuidado).
- **CSP** restritiva (`default-src 'self'`, `connect-src 'self'`): o app não consegue fazer requisições a outros domínios. Nenhuma requisição externa foi observada nos testes.

## Limitações (importante)
1. **PIN NÃO criptografa os dados.** É apenas bloqueio de interface (hash PBKDF2 do PIN de 4–8 dígitos, bloqueio de 30 s após 5 erros). Com apenas o PIN ativo, os dados no IndexedDB ficam legíveis por quem tiver acesso ao perfil do navegador/dispositivo (DevTools, extensões, acesso ao disco). O próprio app informa isso. **Para proteção real, ative o cofre criptografado.**
2. Com o cofre ativo, a chave fica em memória enquanto desbloqueado; malware/extensões no dispositivo desbloqueado não são cobertos.
3. Dados vivem no navegador: limpar dados do site, desinstalar o navegador/PWA ou trocar de dispositivo apaga tudo. **Faça backups.**
4. Sem sincronização entre dispositivos nem recuperação de senha.
5. O modo demonstração usa banco separado (`boldup-finance-demo-v1`); dados reais ficam em `boldup-finance-real-v1`.
6. Restaurar um backup desativa PIN/cofre (precisam ser reconfigurados).

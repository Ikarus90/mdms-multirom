# Como contribuir

O projeto está aberto (MIT): qualquer pessoa pode continuar, fazer fork e publicar a própria versão. Contribuições de volta são bem-vindas, mas não obrigatórias.

1. **Mexeu em `app/mdms`?** rode `PYTHONPATH=app python3 -m mdms cli -o /tmp/t.bin a.bin b.bin` com duas ROMs de teste e abra a
   interface (`PYTHONPATH=app python3 -m mdms`).
2. **Mexeu em `menu/menu.c`?** é obrigatório:
   * `make menu` (precisa de clang com alvo m68k e do `harness/dasm`, ou seja, de Musashi clonado em `harness/musashi` + `make -C harness`);
   * `build.sh` deve terminar com `hazards: 0` — ele recusa `Scc`, `btst Dn`, `subx`, `addx`;
   * `make test` e conferir a imagem; para animação, rode com `--press` e renderize vários quadros.
   * Commite também o `app/mdms/data/menu.bin` atualizado (a CI confere que ele bate com o fonte).
3. Cuidados do compilador m68k (LLVM 18): não use expressões booleanas que virem `Scc`; troque por `if/else` ou tabelas; evite
   `while(n--)` com `u16`; evite multiplicações (use shifts/tabelas); use `REPEAT(n)`.
4. **Nunca** inclua ROMs, BIOS (`tmss.md`) ou áudio/arte protegidos de terceiros.
5. Mensagens de commit curtas, no imperativo. Relate bugs com a ROM de teste (sintética, se possível), o emulador e o resultado.

## Ideias em aberto
* opção na interface para inverter esquerda/direita;
* ajustar a duração da cascata para igualar o 6-Pak (~52 quadros);
* suporte a SRAM por jogo; mapper próprio para jogos grandes;
* testes em hardware real (Mega EverDrive e outros).

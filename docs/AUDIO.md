# Áudio

O menu toca **VGM/VGZ** (YM2612 + SN76489). Forneça seus próprios arquivos na interface (ou `--music`, `--sfx-move`,
`--sfx-confirm` no CLI). Sem arquivos, a ROM sai sem música/sons.

Versões anteriores do projeto traziam três presets “estilo 6-Pak” capturados de uma ROM da Sega. Por serem material protegido
eles **não estão neste repositório**. Se você tiver VGMs próprios, pode colocá-los em `app/mdms/data/presets/` com os nomes
`musica_estilo_6pak.vgm`, `sfx_mover_estilo_6pak.vgm` e `sfx_confirmar_estilo_6pak.vgm` (listados em `project.py`) e eles voltam
a aparecer como opção “preset” — essa pasta já está no `.gitignore`.

Limites: PCM/DAC é ignorado; música até ~64 KB testada; o loop é do início (ou do ponto de loop do VGM).

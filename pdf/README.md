# Сборка PDF для Research 02

Нужна полная установка TeX Live или MacTeX с XeLaTeX и шрифтами Tempora и STIX Two Text. В `research-02.tex` встроены стиль `format-research-paper`, графики TikZ и данные для них.

Выполните из корня репозитория на macOS или Linux

```sh
build_dir="$(mktemp -d)" &&
cp pdf/research-02.tex "$build_dir/" &&
(
  cd "$build_dir" || exit 1
  for pass in 1 2; do
    xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error research-02.tex || exit 1
  done
) && printf '%s\n' "$build_dir/research-02.pdf"
```

При первом проходе XeLaTeX извлекает стиль в `w2m-paper.sty`, при втором обновляет перекрёстные ссылки. Все файлы сборки остаются во временной папке. Последняя строка вывода содержит путь к PDF.

На macOS откройте результат командой `open "$build_dir/research-02.pdf"` в том же терминале.

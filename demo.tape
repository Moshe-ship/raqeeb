# raqeeb demo
Output demo.gif
Set Shell "zsh"
Set FontSize 13
Set Width 1200
Set Height 700
Set Theme "Catppuccin Mocha"
Set TypingSpeed 25ms
Set Padding 16

Hide
Type "source .venv/bin/activate && clear"
Enter
Sleep 500ms
Show

Sleep 300ms
Type "raqeeb scan /tmp/test_rtl.html --severity warning"
Sleep 300ms
Enter
Sleep 5s

Type "raqeeb report /tmp/test_rtl.html"
Sleep 300ms
Enter
Sleep 5s

Sleep 2s

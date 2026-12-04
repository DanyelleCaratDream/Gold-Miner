$ErrorActionPreference = 'Stop'
$dir = 'D:\Gold-Miner'
$shell = [IO.File]::ReadAllText("$dir\.screenshots\shell.html", [Text.Encoding]::UTF8)
$assets = [IO.File]::ReadAllText("$dir\.screenshots\assets.css", [Text.Encoding]::UTF8)
$script = [IO.File]::ReadAllText("$dir\.screenshots\game.script.js", [Text.Encoding]::UTF8)

if (-not $shell.Contains('__ASSETS__')) { throw 'no __ASSETS__ placeholder' }
if (-not $shell.Contains('__SCRIPT__')) { throw 'no __SCRIPT__ placeholder' }
if ($script.Contains('</script')) { throw 'script contains </script' }

$html = $shell.Replace('__ASSETS__', $assets).Replace('__SCRIPT__', $script)
[IO.File]::WriteAllText("$dir\index.html", $html, (New-Object Text.UTF8Encoding($false)))

$out = [IO.File]::ReadAllText("$dir\index.html", [Text.Encoding]::UTF8)
"index.html: $($out.Length) chars, $((Get-Content "$dir\index.html").Count) lines"
"placeholders left: " + ($out.Contains('__ASSETS__') -or $out.Contains('__SCRIPT__'))
"font faces: " + ([regex]::Matches($out, '@font-face')).Count
"open tags script/style: " + ([regex]::Matches($out, '<script>')).Count + '/' + ([regex]::Matches($out, '</script>')).Count
"emoji left: " + ([regex]::Matches($out, '[\u2600-\u27BF]')).Count
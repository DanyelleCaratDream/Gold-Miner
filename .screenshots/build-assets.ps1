$ErrorActionPreference = 'Stop'
$dir = 'D:\Gold-Miner\.screenshots'
$out = New-Object System.Text.StringBuilder

# ---------- fonts ----------
$press = [Convert]::ToBase64String([IO.File]::ReadAllBytes("$dir\fonts\press.woff2"))
$vt = [Convert]::ToBase64String([IO.File]::ReadAllBytes("$dir\fonts\vt323.woff2"))
[void]$out.AppendLine("/* fonts (latin subset, base64) */")
[void]$out.AppendLine("@font-face{font-family:'Press Start 2P';font-style:normal;font-weight:400;font-display:block;src:url(data:font/woff2;base64,$press) format('woff2');}")
[void]$out.AppendLine("@font-face{font-family:'VT323';font-style:normal;font-weight:400;font-display:block;src:url(data:font/woff2;base64,$vt) format('woff2');}")

# ---------- sprites ----------
$maps = [ordered]@{
  arrow = @(
    '.....##.....',
    '....####....',
    '...######...',
    '..########..',
    '.##########.',
    '############',
    '.....##.....',
    '.....##.....',
    '.....##.....',
    '.....##.....',
    '.....##.....',
    '............'
  )
  heart = @(
    '..##....##..',
    '.####..####.',
    '############',
    '############',
    '.##########.',
    '.##########.',
    '..########..',
    '...######...',
    '....####....',
    '.....##.....'
  )
  miner = @(
    '....####....',
    '...######...',
    '..########..',
    '.##########.',
    '.##########.',
    '.##.####.##.',
    '.##.####.##.',
    '.##########.',
    '..########..',
    '...######...',
    '..##....##..',
    '.####..####.',
    '.####..####.',
    '..##....##..',
    '...######...'
  )
  ladder = @(
    '.##......##.',
    '.##......##.',
    '.##########.',
    '.##......##.',
    '.##......##.',
    '.##########.',
    '.##......##.',
    '.##......##.',
    '.##########.',
    '.##......##.',
    '.##......##.',
    '.##########.',
    '.##......##.',
    '.##......##.',
    '.##########.'
  )
}

[void]$out.AppendLine("")
[void]$out.AppendLine("/* pixel sprites: masked with currentColor */")
[void]$out.AppendLine(":root{")
foreach ($name in $maps.Keys) {
  $rows = $maps[$name]
  $h = $rows.Count
  $w = $rows[0].Length
  $rects = ''
  for ($y = 0; $y -lt $h; $y++) {
    $row = $rows[$y]
    if ($row.Length -ne $w) { throw "sprite '$name' row $y width $($row.Length) != $w" }
    $x = 0
    while ($x -lt $w) {
      if ($row[$x] -eq '#') {
        $start = $x
        while ($x -lt $w -and $row[$x] -eq '#') { $x++ }
        $run = $x - $start
        $rects += "<rect x=`"$start`" y=`"$y`" width=`"$run`" height=`"1`"/>"
      } else { $x++ }
    }
  }
  $svg = "<svg xmlns=`"http://www.w3.org/2000/svg`" viewBox=`"0 0 $w $h`" shape-rendering=`"crispEdges`">$rects</svg>"
  $enc = [uri]::EscapeDataString($svg)
  [void]$out.AppendLine("  --sp-${name}:url(`"data:image/svg+xml,$enc`");")
}
[void]$out.AppendLine("}")

[IO.File]::WriteAllText("$dir\assets.css", $out.ToString(), (New-Object System.Text.UTF8Encoding($false)))
"assets.css written: $([IO.File]::ReadAllText("$dir\assets.css").Length) bytes; press b64 $($press.Length), vt b64 $($vt.Length)"
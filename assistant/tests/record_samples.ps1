# Generates test recordings (WAV, 16 kHz, mono) with the Polish Windows voice "Paulina".
param([string]$Directory = "$PSScriptRoot\samples")

Add-Type -AssemblyName System.Speech
New-Item -ItemType Directory -Force $Directory | Out-Null
$sentences = Get-Content "$PSScriptRoot\sentences_pl.txt" -Encoding UTF8 | Where-Object { $_.Trim() }
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$i = 0
foreach ($sentence in $sentences) {
    $i++
    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $synth.SelectVoice('Microsoft Paulina Desktop')
    $synth.SetOutputToWaveFile("$Directory\$('{0:D2}' -f $i).wav", $format)
    $synth.Speak($sentence)
    $synth.Dispose()
}
"Recorded $i samples in $Directory"

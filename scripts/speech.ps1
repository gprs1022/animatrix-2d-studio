param([string]$Job)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
 if (!$Job) { $s.GetInstalledVoices() | Where-Object Enabled | ForEach-Object { $_.VoiceInfo.Name }; return }
 $j = Get-Content -Raw -Encoding UTF8 -LiteralPath $Job | ConvertFrom-Json
 $s.SelectVoice($j.voice)
 $format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(24000,[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono)
 $s.SetOutputToWaveFile($j.wav,$format)
 $s.Speak([string]$j.text)
} finally { $s.Dispose() }
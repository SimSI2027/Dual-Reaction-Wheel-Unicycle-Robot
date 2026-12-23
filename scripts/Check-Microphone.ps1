# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
<#
.SYNOPSIS
Is the microphone alive that the app's spoken "stop" needs? The PC finds out by itself, before the first start of a bench day.

.DESCRIPTION
    .\scripts\Check-Microphone.ps1            # says a sentence through the loudspeaker and listens to it: GOOD, TOO QUIET or NO SIGNAL
    .\scripts\Check-Microphone.ps1 -Silent    # says nothing, only listens for some seconds (talk or clap)

It opens Windows' default microphone with Windows' own speech engine, the one the Balance Control app listens with, and reads only how loud
the sound is, 0 to 100, as the app's own meter does. No sound is kept, written or sent anywhere, and nothing is recognised.

On 19 December 2026 the microphone gave no signal at all and a spoken "stop" was not heard: that is NO SIGNAL here.
A spoken "stop" is an extra in any case. Space, Esc, the controller's B and the power switch do not depend on it.

Exit status: 0 GOOD, 1 TOO QUIET or NO SIGNAL, 2 the check itself could not run (no microphone, no English speech recognition, no voice).
#>
param(
    [int]$Seconds = 4,     # how long it listens with -Silent
    [int]$Least = 10,      # of 100: the app's meter must reach this for a word to be heard at all
    [switch]$Silent
)

if ($PSVersionTable.PSEdition -eq 'Core') {
    # System.Speech belongs to Windows PowerShell 5.1, which every Windows has
    $pass = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath, '-Seconds', $Seconds, '-Least', $Least)
    if ($Silent) { $pass += '-Silent' }
    & powershell.exe @pass
    exit $LASTEXITCODE
}

function Hear([System.Speech.Recognition.SpeechRecognitionEngine]$ear, [double]$seconds, [scriptblock]$until = { $false }) {
    $most = 0
    $end = [DateTime]::UtcNow.AddSeconds($seconds)
    while ([DateTime]::UtcNow -lt $end -and -not (& $until)) {
        $most = [Math]::Max($most, $ear.AudioLevel)
        Start-Sleep -Milliseconds 25
    }
    return $most
}

try {
    Add-Type -AssemblyName System.Speech
    $engine = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() |
        Where-Object { $_.Culture.TwoLetterISOLanguageName -eq 'en' } | Select-Object -First 1
    if (-not $engine) {
        'NO RESULT  Windows has no English speech recognition here (Windows Settings, Time & language, Speech).'
        exit 2
    }
    $ear = New-Object System.Speech.Recognition.SpeechRecognitionEngine($engine)
    $ear.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    $ear.SetInputToDefaultAudioDevice()
    $ear.RecognizeAsync([System.Speech.Recognition.RecognizeMode]::Multiple)
}
catch {
    "NO RESULT  No microphone, or Windows does not let desktop apps use it (Windows Settings, Privacy, Microphone): $($_.Exception.GetType().Name)"
    exit 2
}

try {
    $quiet = Hear $ear 1.0
    if ($Silent) {
        "Listening for $Seconds s: talk, or clap once."
        $loud = Hear $ear $Seconds
    }
    else {
        try {
            $voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
            $voice.SetOutputToDefaultAudioDevice()
            $said = $voice.SpeakAsync('Microphone check. One. Two. Three. Stop.')
            $loud = Hear $ear 8.0 { $said.IsCompleted }
            $loud = [Math]::Max($loud, (Hear $ear 0.5))   # the room's echo and the sound's own delay
        }
        catch {
            "NO RESULT  Windows cannot speak here (no voice or no loudspeaker): $($_.Exception.GetType().Name). Try -Silent and talk."
            exit 2
        }
    }
}
finally {
    $ear.RecognizeAsyncCancel()
    $ear.Dispose()
    if ($voice) { $voice.Dispose() }
}

"Microphone: $quiet of 100 in the quiet second before, $loud of 100 at its loudest; asked for: $Least."
if ($loud -le 0) {
    'NO SIGNAL  The microphone gives nothing at all, as on 19 December. Another input device in Windows Settings, Sound; or it is muted. A spoken "stop" will not be heard.'
    exit 1
}
if ($loud -lt $Least) {
    'TOO QUIET  Raise the input level in Windows Settings, Sound, or bring the microphone nearer. A spoken "stop" may not be heard.'
    exit 1
}
'GOOD       The microphone hears the room. Say "stop" once in the simulator all the same; the keys and the switch stay the stops to rely on.'
exit 0

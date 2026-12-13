param([switch]$NoLaunch, [switch]$Unmute, [int]$TimeoutSec = 180)
# Launch the game via Steam and mute it in the Windows volume mixer (per-app mute).
# Does not touch any game file. Sets the game's per-channel session volume to 0 (or back to 100% with -Unmute).

$src = @"
using System;
using System.Runtime.InteropServices;
namespace PkAudio {
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator {}
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown), ComImport]
interface IMMDeviceEnumerator {
  int EnumAudioEndpoints(int dataFlow, int stateMask, out IMMDeviceCollection devices);
}
[Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387B5E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown), ComImport]
interface IMMDeviceCollection {
  int GetCount(out int count);
  int Item(int index, out IMMDevice device);
}
[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown), ComImport]
interface IMMDevice {
  int Activate(ref Guid iid, int clsCtx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o);
}
[Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown), ComImport]
interface IAudioSessionManager2 {
  int GetAudioSessionControl(IntPtr a, int b, out IntPtr c);
  int GetSimpleAudioVolume(IntPtr a, int b, out IntPtr c);
  int GetSessionEnumerator(out IAudioSessionEnumerator e);
}
[Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown), ComImport]
interface IAudioSessionEnumerator {
  int GetCount(out int count);
  int GetSession(int index, out IAudioSessionControl2 s);
}
[Guid("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown), ComImport]
interface IAudioSessionControl2 {
  int GetState(out int s);
  int GetDisplayName(out IntPtr n);
  int SetDisplayName(IntPtr n, IntPtr g);
  int GetIconPath(out IntPtr n);
  int SetIconPath(IntPtr n, IntPtr g);
  int GetGroupingParam(out Guid g);
  int SetGroupingParam(ref Guid g, IntPtr c);
  int RegisterAudioSessionNotification(IntPtr n);
  int UnregisterAudioSessionNotification(IntPtr n);
  int GetSessionIdentifier(out IntPtr s);
  int GetSessionInstanceIdentifier(out IntPtr s);
  int GetProcessId(out uint pid);
}
// ISimpleAudioVolume is not exposed on sessions on this Windows build; IChannelAudioVolume is.
[Guid("1C158861-B533-4B30-B1CF-E853E51C59B8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown), ComImport]
interface IChannelAudioVolume {
  int GetChannelCount(out uint n);
  int SetChannelVolume(uint i, float v, ref Guid ctx);
  int GetChannelVolume(uint i, out float v);
}
public static class Mixer {
  public static int failed;
  // Sets mute on every audio session (all output devices) owned by the given pids; returns sessions changed.
  public static int SetMute(uint[] pids, bool mute) {
    // Core Audio session volume is only reachable from an MTA thread (no proxy for ISimpleAudioVolume in STA).
    int result = 0;
    var t = new System.Threading.Thread(() => { result = SetMuteMta(pids, mute); });
    t.SetApartmentState(System.Threading.ApartmentState.MTA);
    t.Start(); t.Join();
    return result;
  }
  static int SetMuteMta(uint[] pids, bool mute) {
    int changed = 0; failed = 0;
    var en = (IMMDeviceEnumerator)new MMDeviceEnumerator();
    IMMDeviceCollection col; en.EnumAudioEndpoints(0, 1, out col);
    int nd; col.GetCount(out nd);
    for (int d = 0; d < nd; d++) {
      IMMDevice dev; col.Item(d, out dev);
      Guid iid = typeof(IAudioSessionManager2).GUID; object o;
      if (dev.Activate(ref iid, 23, IntPtr.Zero, out o) != 0) continue;
      var mgr = (IAudioSessionManager2)o;
      IAudioSessionEnumerator se; mgr.GetSessionEnumerator(out se);
      int ns; se.GetCount(out ns);
      for (int i = 0; i < ns; i++) {
        IAudioSessionControl2 s; se.GetSession(i, out s);
        uint pid; s.GetProcessId(out pid);
        if (Array.IndexOf(pids, pid) < 0) continue;
        try {
          var vol = (IChannelAudioVolume)s; Guid g = Guid.Empty;
          uint nc; vol.GetChannelCount(out nc);
          for (uint c = 0; c < nc; c++) vol.SetChannelVolume(c, mute ? 0f : 1f, ref g);
          changed++;
        } catch (Exception) { failed++; }
      }
    }
    return changed;
  }
}
}
"@
Add-Type -TypeDefinition $src

function Get-GamePids { @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like 'PUKEY_GODDESS*' } | ForEach-Object { [uint32]$_.Id }) }

if (-not $NoLaunch -and -not $Unmute -and (Get-GamePids).Count -eq 0) {
  Start-Process "steam://rungameid/4150720"
  Write-Host "已透過 Steam 啟動遊戲，等待遊戲音訊..."
}

$deadline = (Get-Date).AddSeconds($TimeoutSec)
$done = 0
while ((Get-Date) -lt $deadline) {
  $pids = Get-GamePids
  if ($pids.Count -gt 0) {
    $n = [PkAudio.Mixer]::SetMute([uint32[]]$pids, -not $Unmute)
    if ($n -gt 0) { $done = $n; if ($Unmute) { break } }
    # keep re-applying a few seconds after first hit: games may open extra sessions while loading
    if ($done -gt 0 -and -not $Unmute) { Start-Sleep -Milliseconds 200; $script:hits++; if ($script:hits -gt 50) { break }; continue }
  }
  Start-Sleep -Milliseconds 100
}
if ($done -gt 0) { Write-Host ($(if ($Unmute) { "已取消靜音" } else { "已靜音" }) + "（$done 個音訊工作階段）") }
else { Write-Host "逾時：沒有找到遊戲的音訊"; exit 1 }

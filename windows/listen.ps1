# Listens to what the laptop is playing. Symphony uses it to tell music and videos apart from you, and to
# include the people on a call in meeting notes. It can also turn other apps down while you talk to her.
# Sends plain sound (16000 samples a second, 16 bit, one channel) to the listener in Linux.
# It never writes sound to disk, and stops when Symphony closes the pipe.
param([switch]$Mix)  # with this it may also turn other apps down
$code = @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class DeviceEnumerator { }

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator
{
    [PreserveSig] int EnumAudioEndpoints(int flow, int states, out IntPtr devices);
    [PreserveSig] int GetDefaultAudioEndpoint(int flow, int role, out IMMDevice device);
}

[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice
{
    [PreserveSig] int Activate(ref Guid iid, int context, IntPtr options, [MarshalAs(UnmanagedType.IUnknown)] out object result);
    [PreserveSig] int OpenPropertyStore(int access, out IntPtr store);
    [PreserveSig] int GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
}

[ComImport, Guid("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioClient
{
    [PreserveSig] int Initialize(int share, int flags, long buffer, long period, IntPtr format, IntPtr session);
    [PreserveSig] int GetBufferSize(out uint frames);
    [PreserveSig] int GetStreamLatency(out long latency);
    [PreserveSig] int GetCurrentPadding(out uint frames);
    [PreserveSig] int IsFormatSupported(int share, IntPtr format, out IntPtr closest);
    [PreserveSig] int GetMixFormat(out IntPtr format);
    [PreserveSig] int GetDevicePeriod(out long normal, out long minimum);
    [PreserveSig] int Start();
    [PreserveSig] int Stop();
    [PreserveSig] int Reset();
    [PreserveSig] int SetEventHandle(IntPtr handle);
    [PreserveSig] int GetService(ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object service);
}

[ComImport, Guid("C8ADBD64-E71E-48A0-A4DE-185C395CD317"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioCaptureClient
{
    [PreserveSig] int GetBuffer(out IntPtr data, out uint frames, out int flags, out ulong position, out ulong time);
    [PreserveSig] int ReleaseBuffer(uint frames);
    [PreserveSig] int GetNextPacketSize(out uint frames);
}

[ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioSessionManager2
{
    [PreserveSig] int GetAudioSessionControl(IntPtr session, int flags, out IntPtr control);
    [PreserveSig] int GetSimpleAudioVolume(IntPtr session, int flags, out IntPtr volume);
    [PreserveSig] int GetSessionEnumerator(out IAudioSessionEnumerator sessions);
}

[ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioSessionEnumerator
{
    [PreserveSig] int GetCount(out int count);
    [PreserveSig] int GetSession(int index, [MarshalAs(UnmanagedType.IUnknown)] out object session);
}

[ComImport, Guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioSessionControl2
{
    [PreserveSig] int GetState(out int state);
    [PreserveSig] int GetDisplayName(out IntPtr name);
    [PreserveSig] int SetDisplayName(IntPtr name, IntPtr context);
    [PreserveSig] int GetIconPath(out IntPtr path);
    [PreserveSig] int SetIconPath(IntPtr path, IntPtr context);
    [PreserveSig] int GetGroupingParam(out Guid group);
    [PreserveSig] int SetGroupingParam(ref Guid group, IntPtr context);
    [PreserveSig] int RegisterAudioSessionNotification(IntPtr events);
    [PreserveSig] int UnregisterAudioSessionNotification(IntPtr events);
    [PreserveSig] int GetSessionIdentifier([MarshalAs(UnmanagedType.LPWStr)] out string id);
    [PreserveSig] int GetSessionInstanceIdentifier([MarshalAs(UnmanagedType.LPWStr)] out string id);
    [PreserveSig] int GetProcessId(out uint process);
    [PreserveSig] int IsSystemSoundsSession();
}

[ComImport, Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISimpleAudioVolume
{
    [PreserveSig] int SetMasterVolume(float level, IntPtr context);
    [PreserveSig] int GetMasterVolume(out float level);
}

// Turns every other app down while you talk to her, and back up afterwards. Windows remembers how loud each
// app is, so what it was before is kept in a small file in case something crashes or an app closes in between.
public class Mixer
{
    const float Low = 0.15f;  // how much is left of each app's volume
    // Her own voice comes out of these, because Linux plays its sound through them
    static readonly string[] Hers = { "msrdc", "mstsc", "wslhost", "wsl", "wslg" };
    readonly Dictionary<string, float> before = new Dictionary<string, float>();
    readonly string file;
    bool low;

    public Mixer(string file)
    {
        this.file = file;
        try
        {
            foreach (string line in File.ReadAllLines(file))
            {
                string[] part = line.Split(new char[] { '\t' }, 2);
                before[part[1]] = float.Parse(part[0], CultureInfo.InvariantCulture);
            }
        }
        catch (Exception) { }  // usually there is no file
    }

    void Save()
    {
        try
        {
            if (before.Count == 0) { File.Delete(file); return; }
            List<string> lines = new List<string>();
            foreach (KeyValuePair<string, float> b in before) lines.Add(b.Value.ToString(CultureInfo.InvariantCulture) + "\t" + b.Key);
            File.WriteAllLines(file, lines.ToArray());
        }
        catch (Exception) { }
    }

    public class App { public string Id; public Func<float> Get; public Action<float> Set; }

    // Every app that has sound open right now
    protected virtual List<App> Apps()
    {
        List<App> apps = new List<App>();
        IMMDevice device; object o; IAudioSessionEnumerator sessions; int count;
        Guid manager = new Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F");
        if (((IMMDeviceEnumerator)new DeviceEnumerator()).GetDefaultAudioEndpoint(0, 0, out device) < 0) return apps;
        if (device.Activate(ref manager, 23, IntPtr.Zero, out o) < 0) return apps;
        if (((IAudioSessionManager2)o).GetSessionEnumerator(out sessions) < 0 || sessions.GetCount(out count) < 0) return apps;
        for (int i = 0; i < count; i++)
        {
            if (sessions.GetSession(i, out o) < 0) continue;
            IAudioSessionControl2 session = o as IAudioSessionControl2;
            ISimpleAudioVolume volume = o as ISimpleAudioVolume;
            string id; uint process;
            if (session == null || volume == null || session.IsSystemSoundsSession() == 0) continue;
            if (session.GetProcessId(out process) < 0 || session.GetSessionIdentifier(out id) < 0 || string.IsNullOrEmpty(id)) continue;
            string name;
            try { using (Process p = Process.GetProcessById((int)process)) name = p.ProcessName.ToLowerInvariant(); }
            catch (Exception) { continue; }  // it just closed
            if (Array.IndexOf(Hers, name) >= 0) continue;
            apps.Add(new App
            {
                Id = id,
                Get = delegate { float v; return volume.GetMasterVolume(out v) < 0 ? -1 : v; },
                Set = delegate(float v) { volume.SetMasterVolume(v, IntPtr.Zero); }
            });
        }
        return apps;
    }

    // Called when something changes and every second or so, which also catches apps that start in between
    void Apply(int steps)
    {
        List<App> move = new List<App>(); List<float> from = new List<float>(), to = new List<float>();
        List<string> done = new List<string>();
        foreach (App app in Apps())
        {
            float now = app.Get(), was;
            if (now < 0) continue;
            bool known = before.TryGetValue(app.Id, out was);
            if (low)
            {
                if (!known) { if (now < 0.02f) continue; before[app.Id] = was = now; }
                if (now <= was * Low + 0.01f) continue;
                move.Add(app); from.Add(now); to.Add(was * Low);
            }
            else if (known)
            {
                done.Add(app.Id);
                // If you moved its volume yourself in between, leave it the way you put it
                if (Math.Abs(now - was * Low) < 0.03f) { move.Add(app); from.Add(now); to.Add(was); }
            }
        }
        if (low) Save();  // before touching anything
        for (int i = 1; i <= steps && move.Count > 0; i++)
        {
            for (int k = 0; k < move.Count; k++) move[k].Set(from[k] + (to[k] - from[k]) * i / steps);
            if (i < steps) Thread.Sleep(25);
        }
        if (done.Count > 0) { foreach (string id in done) before.Remove(id); Save(); }
    }

    public void Turn(bool down)
    {
        lock (before) { try { if (low == down) return; low = down; Apply(down ? 3 : 10); } catch (Exception e) { Problem(e); } }
    }

    public void Look()
    {
        lock (before) { try { if (low || before.Count > 0) Apply(1); } catch (Exception e) { Problem(e); } }
    }

    bool told;
    void Problem(Exception e) { if (!told) Console.Error.WriteLine("  (could not change the volume of other apps: " + e.Message + ")"); told = true; }
}

// Mixes all channels into one and lowers the rate by averaging
public class Squeeze
{
    readonly int channels, bytes; readonly bool real; readonly double step;
    double sum, filled; int count;
    public Squeeze(int channels, int rate, int bits, bool real)
    {
        this.channels = channels; this.bytes = bits / 8; this.real = real; step = 16000.0 / rate;
    }
    public int FrameSize { get { return channels * bytes; } }
    double Sample(byte[] b, int i)
    {
        if (real) return BitConverter.ToSingle(b, i);
        if (bytes == 2) return BitConverter.ToInt16(b, i) / 32768.0;
        if (bytes == 3) return ((b[i] << 8 | b[i + 1] << 16 | b[i + 2] << 24) >> 8) / 8388608.0;
        return BitConverter.ToInt32(b, i) / 2147483648.0;
    }
    public void Add(byte[] data, int frames, List<byte> output)
    {
        for (int f = 0; f < frames; f++)
        {
            double v = 0;
            if (data != null) for (int c = 0; c < channels; c++) v += Sample(data, f * FrameSize + c * bytes);
            sum += v / channels; count++; filled += step;
            while (filled >= 1)
            {
                short s = (short)Math.Max(-32768, Math.Min(32767, sum / Math.Max(1, count) * 32767));
                output.Add((byte)s); output.Add((byte)(s >> 8));
                filled -= 1;
                if (filled < 1) { sum = 0; count = 0; }
            }
        }
    }
}

public static class Listener
{
    static readonly Stream Out = Console.OpenStandardOutput();
    static readonly Stopwatch Clock = new Stopwatch();
    static long sent;  // samples
    static readonly Mixer Others = new Mixer(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Symphony", "volumes.txt"));

    static void Leave(int code) { Others.Turn(false); Environment.Exit(code); }  // never leave other apps quiet

    static void Check(int result, string what)
    {
        if (result < 0) throw new Exception(what + " 0x" + result.ToString("X8"));
    }

    static string DefaultId(IMMDeviceEnumerator all)
    {
        IMMDevice d; string id;
        if (all.GetDefaultAudioEndpoint(0, 0, out d) < 0 || d.GetId(out id) < 0) return "";
        return id;
    }

    static void Send(List<byte> sound)
    {
        if (sound.Count == 0) return;
        Out.Write(sound.ToArray(), 0, sound.Count);
        Out.Flush();
        sent += sound.Count / 2;
        sound.Clear();
    }

    // Windows sends nothing at all while nothing is playing, so fill the gaps with silence to keep time
    static void FillGaps(List<byte> sound)
    {
        long behind = (long)(Clock.Elapsed.TotalSeconds * 16000) - sent - sound.Count / 2;
        if (behind > 8000) for (long i = 0; i < (behind - 1600) * 2; i++) sound.Add(0);
    }

    // Record from the current speakers until they change
    static void Record(IMMDeviceEnumerator all)
    {
        IMMDevice device; object o; IntPtr f;
        Check(all.GetDefaultAudioEndpoint(0, 0, out device), "no speakers");
        string id; device.GetId(out id);
        Guid audio = new Guid("1CB9AD4C-DBFA-4C32-B178-C2F568A703B2"), capture = new Guid("C8ADBD64-E71E-48A0-A4DE-185C395CD317");
        Check(device.Activate(ref audio, 23, IntPtr.Zero, out o), "activate");
        IAudioClient client = (IAudioClient)o;
        Check(client.GetMixFormat(out f), "format");
        int tag = (ushort)Marshal.ReadInt16(f, 0), channels = Marshal.ReadInt16(f, 2), rate = Marshal.ReadInt32(f, 4), bits = Marshal.ReadInt16(f, 14);
        bool real = tag == 3 || (tag == 0xFFFE && Marshal.ReadInt32(f, 24) == 3);
        Squeeze squeeze = new Squeeze(channels, rate, bits, real);
        Check(client.Initialize(0, 0x00020000, 10000000, 0, f, IntPtr.Zero), "initialize");  // 0x00020000 means "what is playing"
        Marshal.FreeCoTaskMem(f);
        Check(client.GetService(ref capture, out o), "service");
        IAudioCaptureClient reader = (IAudioCaptureClient)o;
        Check(client.Start(), "start");
        List<byte> sound = new List<byte>();
        double looked = Clock.Elapsed.TotalSeconds;
        try
        {
            while (true)
            {
                Thread.Sleep(50);
                uint waiting;
                Check(reader.GetNextPacketSize(out waiting), "packet");
                while (waiting > 0)
                {
                    IntPtr data; uint frames; int flags; ulong a, b;
                    Check(reader.GetBuffer(out data, out frames, out flags, out a, out b), "buffer");
                    byte[] raw = null;
                    if ((flags & 2) == 0) { raw = new byte[frames * squeeze.FrameSize]; Marshal.Copy(data, raw, 0, raw.Length); }  // 2 means silent
                    reader.ReleaseBuffer(frames);
                    squeeze.Add(raw, (int)frames, sound);
                    Check(reader.GetNextPacketSize(out waiting), "packet");
                }
                FillGaps(sound);
                Send(sound);
                if (Clock.Elapsed.TotalSeconds - looked > 2)  // headphones plugged in or taken out?
                {
                    looked = Clock.Elapsed.TotalSeconds;
                    if (DefaultId(all) != id) return;
                }
            }
        }
        finally { client.Stop(); Marshal.ReleaseComObject(reader); Marshal.ReleaseComObject(client); }
    }

    public static void Run(bool mix)
    {
        Thread watch = new Thread(delegate()
        {
            // Symphony writes LOW when you start talking to her and BACK when you are done
            StreamReader input = new StreamReader(Console.OpenStandardInput());
            string line;
            try
            {
                while ((line = input.ReadLine()) != null)
                {
                    if (line == "LOW" && mix) Others.Turn(true);
                    if (line == "BACK") Others.Turn(false);
                }
            }
            catch (Exception) { }  // Linux was shut down
            Leave(0);
        });
        watch.IsBackground = true;
        watch.Start();
        Thread look = new Thread(delegate() { while (true) { Others.Look(); Thread.Sleep(1000); } });
        look.IsBackground = true;
        if (mix) look.Start();
        Thread work = new Thread(delegate()
        {
            Clock.Start();
            int failed = 0;
            while (true)
            {
                double began = Clock.Elapsed.TotalSeconds;
                try { Record((IMMDeviceEnumerator)new DeviceEnumerator()); failed = 0; }
                catch (IOException) { Leave(0); }  // Symphony closed the pipe
                catch (Exception e)
                {
                    if (Clock.Elapsed.TotalSeconds - began > 10) failed = 0;
                    if (++failed >= 5) { Console.Error.WriteLine("  (laptop sound: " + e.Message + ")"); Leave(3); }
                    Thread.Sleep(1000);
                }
            }
        });
        work.SetApartmentState(ApartmentState.MTA);
        work.Start();
        work.Join();
    }
}
'@
try {
    Add-Type -IgnoreWarnings -TypeDefinition $code
    [Listener]::Run($Mix.IsPresent)
}
catch {
    [Console]::Error.WriteLine("  (laptop sound: $_)")
    exit 3
}

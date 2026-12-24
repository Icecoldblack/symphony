# Listens to what the laptop is playing, so meeting notes include the people on a call.
# Sends plain sound (16000 samples a second, 16 bit, one channel) to the listener in Linux.
# It only runs during a recording, writes nothing to disk, and stops when Symphony closes the pipe.
$code = @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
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

    public static void Run()
    {
        Thread watch = new Thread(delegate()
        {
            Stream input = Console.OpenStandardInput();
            while (input.ReadByte() >= 0) { }
            Environment.Exit(0);
        });
        watch.IsBackground = true;
        watch.Start();
        Thread work = new Thread(delegate()
        {
            Clock.Start();
            int failed = 0;
            while (true)
            {
                double began = Clock.Elapsed.TotalSeconds;
                try { Record((IMMDeviceEnumerator)new DeviceEnumerator()); failed = 0; }
                catch (IOException) { Environment.Exit(0); }  // Symphony closed the pipe
                catch (Exception e)
                {
                    if (Clock.Elapsed.TotalSeconds - began > 10) failed = 0;
                    if (++failed >= 5) { Console.Error.WriteLine("  (laptop sound: " + e.Message + ")"); Environment.Exit(3); }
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
    [Listener]::Run()
}
catch {
    [Console]::Error.WriteLine("  (laptop sound: $_)")
    exit 3
}

# Symphony's island. The listener in Linux sends it one command per line.
$code = @'
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Threading;
using Forms = System.Windows.Forms;
using GDI = System.Drawing;

public class IslandView : FrameworkElement
{
    const double MaxText = 380, Line = 24, MaxLines = 6, Top = 14, Dots = 90;
    const double Golden = 2.39996323;
    static readonly Typeface Face = new Typeface(new FontFamily("Segoe UI Variable Text, Segoe UI"),
        FontStyles.Normal, FontWeights.Medium, FontStretches.Normal);
    readonly System.Diagnostics.Stopwatch clock = System.Diagnostics.Stopwatch.StartNew();
    double last, t, spin, w = 130, h = 48, vw, vh, show, vshow, level, target, think, hover, scroll, fade = 1;
    string text = "", said = "";
    FormattedText shown;
    bool wordy;
    public bool Wanted;
    public string Mode = "listen";
    public Action Closed, Stopped;

    // While a meeting is recorded, the island shrinks to a red dot and a clock instead of hiding
    double small, drawn;
    double recorded;  // clock time when the recording began
    public bool Recording;
    public void Record(double seconds) { Recording = seconds >= 0; recorded = clock.Elapsed.TotalSeconds - seconds; }
    // The red dot can stay up for hours, so draw it only four times a second once it is still
    public bool Resting
    {
        get
        {
            if (!Recording || Wanted || IsMouseOver || hover > 0.01 || small < 0.995 || Math.Abs(vw) + Math.Abs(vshow) > 0.05) return false;
            return clock.Elapsed.TotalSeconds - drawn < 0.25;
        }
    }
    FormattedText Time()
    {
        int s = (int)Math.Max(0, clock.Elapsed.TotalSeconds - recorded);
        string x = hover > 0.5 ? "Stop" : s >= 3600 ? string.Format("{0}:{1:00}:{2:00}", s / 3600, s / 60 % 60, s % 60) : string.Format("{0}:{1:00}", s / 60, s % 60);
        return new FormattedText(x, CultureInfo.InvariantCulture, FlowDirection.LeftToRight, Face, 15, Brushes.White,
            VisualTreeHelper.GetDpi(this).PixelsPerDip);
    }

    public void Say(string s) { text = (text + " " + s).Trim(); wordy = true; Remake(); }
    public void Clear() { text = ""; said = ""; wordy = false; scroll = 0; Remake(); }
    public void You(string s) { text = ""; said = s; wordy = false; scroll = 0; fade = 0; Remake(); }
    public void Level(double v) { target = Math.Max(0, Math.Min(1, v)); }
    public void Open() { show = Math.Max(show, 0); Wanted = true; }
    public bool Gone { get { return !Wanted && !Recording && show < 0.01; } }

    void Remake()
    {
        string s = wordy ? text : (said.Length > 0 ? said : "Listening");
        shown = new FormattedText(s, CultureInfo.CurrentUICulture, FlowDirection.LeftToRight, Face, 17, Brushes.White,
            VisualTreeHelper.GetDpi(this).PixelsPerDip);
        shown.MaxTextWidth = MaxText;
        shown.LineHeight = Line;
        shown.Trimming = TextTrimming.None;
        if (!wordy) { shown.MaxLineCount = 2; shown.Trimming = TextTrimming.CharacterEllipsis; }
    }

    // A spring that settles quickly with a very small overshoot
    static void Spring(ref double x, ref double v, double to, double dt, double stiff, double damp)
    {
        int n = Math.Max(1, (int)Math.Ceiling(dt / 0.008));
        for (int i = 0; i < n; i++) { v += ((to - x) * stiff - v * damp) * dt / n; x += v * dt / n; }
    }

    public void Step()
    {
        double now = clock.Elapsed.TotalSeconds, dt = Math.Min(0.05, now - last);
        last = now;
        if (dt <= 0) return;
        drawn = now;
        bool tiny = Recording && !Wanted;
        small += ((tiny ? 1 : 0) - small) * Math.Min(1, dt * 11);
        if (shown == null) Remake();
        t += dt;
        bool thinking = Mode == "think";
        think += ((thinking ? 1 : 0) - think) * Math.Min(1, dt * 7);
        target *= Math.Exp(-dt * 5);
        level += ((thinking ? 0 : target) - level) * Math.Min(1, dt * 16);
        hover += ((IsMouseOver ? 1 : 0) - hover) * Math.Min(1, dt * 12);
        fade += (1 - fade) * Math.Min(1, dt * 9);
        spin += dt * (0.7 + 2.6 * think + 1.2 * level);
        double lines = Math.Min(MaxLines * Line, shown.Height);
        Spring(ref w, ref vw, tiny ? (clock.Elapsed.TotalSeconds - recorded >= 3600 ? 112 : 88) : shown.WidthIncludingTrailingWhitespace + 64 + 26 + 24 * hover, dt, 260, 27);
        Spring(ref h, ref vh, tiny ? 32 : Math.Max(48, lines + 24), dt, 260, 27);
        bool up = Wanted || Recording;
        Spring(ref show, ref vshow, up ? 1 : 0, dt, up ? 230 : 300, up ? 24 : 34);
        scroll += (Math.Max(0, shown.Height - lines) - scroll) * Math.Min(1, dt * 6);
        InvalidateVisual();
    }

    Rect Pill()
    {
        double s = 0.86 + 0.14 * show;
        double pw = Math.Max(48, w) * s, ph = Math.Max(30, h) * s;
        return new Rect((ActualWidth - pw) / 2, Top - (1 - show) * (ph + Top + 20), pw, ph);
    }

    static Brush Paint(byte a, byte r, byte g, byte b)
    {
        SolidColorBrush x = new SolidColorBrush(Color.FromArgb(a, r, g, b));
        x.Freeze();
        return x;
    }
    static readonly Brush Black = Paint(255, 0, 0, 0);
    static readonly Pen Edge = MakeEdge();
    static Pen MakeEdge() { Pen p = new Pen(Paint(38, 255, 255, 255), 1); p.Freeze(); return p; }
    static readonly Brush[] Shade = MakeShade();
    static Brush[] MakeShade()  // dot colours from far (dim violet) to near (bright)
    {
        Brush[] b = new Brush[17];
        for (int i = 0; i < b.Length; i++)
        {
            double d = i / 16.0;
            b[i] = Paint((byte)(64 + 191 * d), (byte)(150 + 105 * d), (byte)(130 + 105 * d), 255);
        }
        return b;
    }

    protected override void OnRender(DrawingContext dc)
    {
        if (shown == null || show < 0.005) return;
        Rect p = Pill();
        double r = Math.Min(26, p.Height / 2), seen = Math.Max(0, Math.Min(1, show));
        for (int i = 9; i > 0; i--)  // soft shadow
            dc.DrawRoundedRectangle(Paint((byte)(7 * seen), 0, 0, 0), null,
                new Rect(p.X - i * 1.6, p.Y - i * 1.6 + 5, p.Width + i * 3.2, p.Height + i * 3.2), r + i * 1.6, r + i * 1.6);
        dc.DrawRoundedRectangle(Black, Edge, p, r, r);
        RectangleGeometry inside = new RectangleGeometry(p, r, r);
        inside.Freeze();
        dc.PushClip(inside);

        if (Recording)
        {
            double beat = 0.72 + 0.28 * Math.Sin(t * 3), at = p.X + 14 + 6 * small;
            dc.DrawEllipse(Paint((byte)(255 * beat), 255, 59, 48), null, new Point(at, p.Y + (small > 0.5 ? p.Height / 2 : 13)), 3.2 + 1.8 * small, 3.2 + 1.8 * small);
            if (small > 0.5)
            {
                if (hover > 0.5)  // the dot turns into a stop button under the mouse
                {
                    dc.DrawRoundedRectangle(Black, null, new Rect(at - 7, p.Y + p.Height / 2 - 7, 14, 14), 0, 0);
                    dc.DrawRoundedRectangle(Paint(255, 255, 59, 48), null, new Rect(at - 5, p.Y + p.Height / 2 - 5, 10, 10), 2, 2);
                }
                dc.PushOpacity(Math.Min(1, small * 2 - 1));
                FormattedText time = Time();
                dc.DrawText(time, new Point(p.X + 33, p.Y + p.Height / 2 - time.Height / 2));
                dc.Pop();
            }
        }
        dc.PushOpacity(Math.Max(0, 1 - small * 2));

        double cx = p.X + 34, cy = p.Y + p.Height / 2, size = 13.5;
        for (int i = 0; i < Dots; i++)
        {
            double z = 1 - 2 * (i + 0.5) / Dots, ring = Math.Sqrt(1 - z * z), a = i * Golden + spin;
            double grow = 1 + 0.42 * level * Math.Sin(i * 1.7 + t * 8) + 0.10 * level + 0.05 * think * Math.Sin(z * 5 + t * 5);
            double near = (Math.Sin(a) * ring + 1) / 2;
            double dot = 0.6 + 0.75 * near;
            dc.DrawEllipse(Shade[(int)(near * 16)], null, new Point(cx + Math.Cos(a) * ring * size * grow, cy + z * size * grow), dot, dot);
        }

        double view = p.Height - 24, tall = Math.Min(shown.Height, MaxLines * Line);
        double alpha = wordy ? 1 : (said.Length > 0 ? 0.62 + 0.2 * Math.Sin(t * 4) * think : 0.9);
        dc.PushOpacity(Math.Max(0, Math.Min(1, alpha * fade)));
        RectangleGeometry window = new RectangleGeometry(new Rect(p.X + 60, p.Y + 11, Math.Max(1, p.Width - 60), Math.Max(1, p.Height - 20)));
        window.Freeze();
        dc.PushClip(window);
        dc.DrawText(shown, new Point(p.X + 64, p.Y + (p.Height - tall) / 2 - scroll - 1));
        dc.Pop();
        dc.Pop();

        if (hover > 0.03 && small < 0.5)
        {
            Pen x = new Pen(Paint((byte)(200 * Math.Min(1, hover)), 255, 255, 255), 1.6);
            x.StartLineCap = PenLineCap.Round; x.EndLineCap = PenLineCap.Round;
            Point c = Cross(p);
            dc.DrawLine(x, new Point(c.X - 4, c.Y - 4), new Point(c.X + 4, c.Y + 4));
            dc.DrawLine(x, new Point(c.X + 4, c.Y - 4), new Point(c.X - 4, c.Y + 4));
        }
        dc.Pop();
        dc.Pop();
    }

    // While she is showing text, the red dot and the orb next to it are the stop button
    bool OnDot(Point m) { return Recording && m.X < Pill().X + 58; }

    static Point Cross(Rect p) { return new Point(p.Right - 22, p.Y + 24); }

    protected override HitTestResult HitTestCore(PointHitTestParameters q)
    {
        return Pill().Contains(q.HitPoint) ? new PointHitTestResult(this, q.HitPoint) : null;
    }
    protected override void OnMouseMove(MouseEventArgs e)
    {
        Cursor = small >= 0.5 || OnDot(e.GetPosition(this)) || (e.GetPosition(this) - Cross(Pill())).Length < 16 ? Cursors.Hand : Cursors.Arrow;
    }
    protected override void OnMouseLeftButtonUp(MouseButtonEventArgs e)
    {
        if (small >= 0.5 || OnDot(e.GetPosition(this))) { if (Recording && Stopped != null) Stopped(); return; }
        if ((e.GetPosition(this) - Cross(Pill())).Length < 16 && Closed != null) Closed();
    }
}

// The keyboard shortcut. Windows only reports this one combination, never anything else you type.
public static class Shortcut
{
    [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr window, int id, uint hold, uint key);
    [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr window, int id);
    const int Id = 1, Pressed = 0x0312;  // Pressed is WM_HOTKEY, the message Windows sends
    const uint NoRepeat = 0x4000;        // holding it down counts as one press
    public static string Name = "";      // like "Ctrl + Alt + Y", or empty while there is none
    public static Action Changed;
    static DispatcherTimer again;
    static bool listening;

    static void Tell(string line) { Console.Out.WriteLine(line); Console.Out.Flush(); }

    // The order looks like "3 89 Ctrl + Alt + Y": the keys to hold, the last key, and how to show it
    public static void Use(string order)
    {
        string[] part = order.Split(new char[] { ' ' }, 3);
        uint hold = uint.Parse(part[0]) | NoRepeat, key = uint.Parse(part[1]);
        if (!listening) { listening = true; ComponentDispatcher.ThreadFilterMessage += Hear; }
        if (again != null) again.Stop();
        UnregisterHotKey(IntPtr.Zero, Id);
        Name = "";
        if (Try(hold, key, part[2])) return;
        // After a restart the old island can hold it for a moment, so keep trying before giving up
        int left = 15;
        again = new DispatcherTimer();
        again.Interval = TimeSpan.FromSeconds(1);
        again.Tick += delegate
        {
            if (Try(hold, key, part[2])) again.Stop();
            else if (--left <= 0) { again.Stop(); Tell("SHORTCUT taken"); }
        };
        again.Start();
    }

    static bool Try(uint hold, uint key, string name)
    {
        if (!RegisterHotKey(IntPtr.Zero, Id, hold, key)) return false;
        Name = name;
        if (Changed != null) Changed();
        return true;
    }

    static void Hear(ref MSG m, ref bool handled)
    {
        if (m.message != Pressed || m.wParam.ToInt64() != Id) return;
        handled = true;
        Tell("TALK");
    }
}

public static class Island
{
    [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int i);
    [DllImport("user32.dll")] static extern int SetWindowLong(IntPtr h, int i, int v);
    [DllImport("user32.dll")] static extern void keybd_event(byte k, byte s, uint f, UIntPtr e);
    static Window win;
    static IslandView view;
    static Forms.NotifyIcon tray;
    static bool moving, ready;
    static Forms.ToolStripItem stop;

    static void Leave(int code) { if (tray != null) tray.Visible = false; Environment.Exit(code); }

    // The listener reads this line and finishes the meeting notes
    static void AskToStop() { Console.Out.WriteLine("STOP"); Console.Out.Flush(); }

    // What the tray icon says when the mouse is over it. Windows allows 63 letters.
    static void ShowIdle()
    {
        tray.Text = "Symphony is listening. " + (Shortcut.Name == "" ? "Say Hey Symphony" : "Shortcut: " + Shortcut.Name);
    }

    static void Place()
    {
        Rect a = SystemParameters.WorkArea;
        win.Left = a.Left + (a.Width - win.Width) / 2;
        win.Top = a.Top;
    }

    static void Appear()
    {
        Place();
        win.Show(); win.Topmost = false; win.Topmost = true;
        if (!moving) { moving = true; CompositionTarget.Rendering += Tick; }
    }

    static void Tick(object s, EventArgs e)
    {
        if (view.Resting) return;
        view.Step();
        if (view.Gone) { CompositionTarget.Rendering -= Tick; moving = false; win.Hide(); }
    }

    static void Do(string line)
    {
        int cut = line.IndexOf(' ');
        string cmd = cut < 0 ? line : line.Substring(0, cut), text = cut < 0 ? "" : line.Substring(cut + 1).Trim();
        switch (cmd)
        {
            case "READY":
                ready = true;
                ShowIdle();
                tray.ShowBalloonTip(4000, "Symphony is ready", "Just say \"Hey Symphony\"" + (Shortcut.Name == "" ? "." : " or press " + Shortcut.Name + "."), Forms.ToolTipIcon.None);
                break;
            case "SHOW":
                view.Clear(); view.Mode = "listen"; view.Open(); Appear();
                break;
            case "REC":
                double from;
                if (!double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out from)) from = -1;  // "off"
                view.Record(from);
                stop.Visible = from >= 0;
                if (from < 0) ShowIdle(); else tray.Text = "Symphony is recording a meeting";
                if (from >= 0) Appear();
                break;
            case "SHORTCUT": Shortcut.Use(text); break;
            case "HIDE": view.Wanted = false; break;
            case "CLEAR": view.Clear(); break;
            case "STATUS":
                view.Mode = text.StartsWith("Think") || text.StartsWith("Search") ? "think" : text.StartsWith("Speak") ? "speak" : "listen";
                break;
            case "YOU": view.You(text); break;
            case "SAY": view.Say(text); break;
            case "LEVEL":
                double v;
                if (double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out v)) view.Level(v);
                break;
            case "KEYS":
                string[] k = text.Split(' ');
                for (int i = 0; i < int.Parse(k[1]); i++) { byte c = byte.Parse(k[0]); keybd_event(c, 0, 1, UIntPtr.Zero); keybd_event(c, 0, 3, UIntPtr.Zero); }
                break;
        }
    }

    static GDI.Icon MakeIcon()
    {
        GDI.Bitmap b = new GDI.Bitmap(32, 32);
        using (GDI.Graphics g = GDI.Graphics.FromImage(b))
        {
            g.SmoothingMode = GDI.Drawing2D.SmoothingMode.AntiAlias;
            g.FillEllipse(GDI.Brushes.Black, 0, 0, 31, 31);
            for (int i = 0; i < 26; i++)
            {
                double z = 1 - 2 * (i + 0.5) / 26, r = Math.Sqrt(1 - z * z), a = i * 2.39996323, n = (Math.Sin(a) * r + 1) / 2;
                float d = (float)(1.6 + 2.2 * n);
                using (GDI.SolidBrush q = new GDI.SolidBrush(GDI.Color.FromArgb((int)(90 + 165 * n), 205, 190, 255)))
                    g.FillEllipse(q, (float)(15.5 + Math.Cos(a) * r * 11) - d / 2, (float)(15.5 + z * 11) - d / 2, d, d);
            }
        }
        return GDI.Icon.FromHandle(b.GetHicon());
    }

    public static void Run()
    {
        view = new IslandView();
        view.Closed = delegate { Leave(10); };
        view.Stopped = AskToStop;
        Shortcut.Changed = delegate { if (ready && !view.Recording) ShowIdle(); };
        win = new Window();
        win.Title = "Symphony"; win.WindowStyle = WindowStyle.None; win.ResizeMode = ResizeMode.NoResize;
        win.AllowsTransparency = true; win.Background = null; win.Topmost = true;
        win.ShowInTaskbar = false; win.ShowActivated = false; win.Focusable = false;
        win.Width = 560; win.Height = 230; win.Content = view;
        TextOptions.SetTextRenderingMode(win, TextRenderingMode.Grayscale);
        win.SourceInitialized += delegate   // never take the keyboard away, and stay out of Alt+Tab
        {
            IntPtr h = new WindowInteropHelper(win).Handle;
            SetWindowLong(h, -20, GetWindowLong(h, -20) | 0x08000000 | 0x80);
        };
        win.Closing += delegate { Leave(10); };

        tray = new Forms.NotifyIcon();
        tray.Icon = MakeIcon(); tray.Text = "Symphony is starting"; tray.Visible = true;
        Forms.ContextMenuStrip menu = new Forms.ContextMenuStrip();
        stop = menu.Items.Add("Stop recording");
        stop.Click += delegate { AskToStop(); };
        stop.Visible = false;
        menu.Items.Add("Turn Symphony off").Click += delegate { Leave(10); };
        tray.ContextMenuStrip = menu;

        Dispatcher ui = Dispatcher.CurrentDispatcher;
        ui.UnhandledException += delegate(object s, DispatcherUnhandledExceptionEventArgs e)
        {
            e.Handled = true;
            Console.Error.WriteLine("  (popup: " + e.Exception + ")");
            Leave(3);   // the listener then opens the simpler popup
        };
        Thread reader = new Thread(delegate()
        {
            using (StreamReader r = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false)))
            {
                string line;
                while ((line = r.ReadLine()) != null) { string l = line; ui.BeginInvoke(new Action(delegate { Do(l); })); }
            }
            ui.BeginInvoke(new Action(delegate { Leave(0); }));
        });
        reader.IsBackground = true;
        reader.Start();
        Dispatcher.Run();
    }
}
'@
try {
    Add-Type -IgnoreWarnings -TypeDefinition $code -ReferencedAssemblies PresentationFramework, PresentationCore, WindowsBase, System.Xaml, System.Windows.Forms, System.Drawing
    [Island]::Run()
}
catch {
    [Console]::Error.WriteLine("  (popup: $_)")
    exit 3
}

# Symphony popup. The listener in Linux sends it one command per line.
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase, System.Windows.Forms, System.Drawing

[xml]$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="Symphony" WindowStyle="None" AllowsTransparency="True" Background="Transparent"
        Topmost="True" ShowInTaskbar="False" ShowActivated="False" ResizeMode="NoResize"
        Width="500" SizeToContent="Height" FontFamily="Segoe UI" Opacity="0">
  <Grid Margin="28">
    <Border CornerRadius="28">
      <Border.Background>
        <LinearGradientBrush StartPoint="0,0" EndPoint="1,1">
          <GradientStop Color="#F5161B2E" Offset="0"/>
          <GradientStop Color="#F50A0D18" Offset="1"/>
        </LinearGradientBrush>
      </Border.Background>
      <Border.Effect>
        <DropShadowEffect x:Name="Aura" Color="#38BDF8" BlurRadius="26" ShadowDepth="0" Opacity="0.45"/>
      </Border.Effect>
    </Border>
    <Border CornerRadius="28" BorderThickness="1.2">
      <Border.BorderBrush>
        <LinearGradientBrush StartPoint="0,0" EndPoint="1,1">
          <GradientStop x:Name="EdgeA" Color="#38BDF8" Offset="0"/>
          <GradientStop Color="#22FFFFFF" Offset="0.45"/>
          <GradientStop x:Name="EdgeB" Color="#38BDF8" Offset="1"/>
        </LinearGradientBrush>
      </Border.BorderBrush>
    </Border>
    <Grid Margin="18,16,18,18">
      <Grid.ColumnDefinitions>
        <ColumnDefinition Width="72"/>
        <ColumnDefinition Width="*"/>
      </Grid.ColumnDefinitions>
      <Grid Width="64" Height="64" VerticalAlignment="Top" HorizontalAlignment="Left">
        <Ellipse x:Name="Halo" RenderTransformOrigin="0.5,0.5">
          <Ellipse.Fill>
            <RadialGradientBrush>
              <GradientStop x:Name="HaloIn" Color="#38BDF8" Offset="0.25"/>
              <GradientStop x:Name="HaloOut" Color="#0038BDF8" Offset="1"/>
            </RadialGradientBrush>
          </Ellipse.Fill>
          <Ellipse.RenderTransform><ScaleTransform x:Name="HaloSize"/></Ellipse.RenderTransform>
        </Ellipse>
        <Ellipse x:Name="Ring" Width="50" Height="50" StrokeThickness="2" StrokeDashArray="20 9" StrokeDashCap="Round" RenderTransformOrigin="0.5,0.5">
          <Ellipse.Stroke><SolidColorBrush x:Name="RingColor" Color="#38BDF8"/></Ellipse.Stroke>
          <Ellipse.RenderTransform><RotateTransform x:Name="RingTurn"/></Ellipse.RenderTransform>
        </Ellipse>
        <Ellipse Width="32" Height="32" RenderTransformOrigin="0.5,0.5">
          <Ellipse.Fill>
            <RadialGradientBrush GradientOrigin="0.35,0.3">
              <GradientStop Color="#FFFFFF" Offset="0"/>
              <GradientStop x:Name="CoreMid" Color="#38BDF8" Offset="0.45"/>
              <GradientStop x:Name="CoreEdge" Color="#1D4ED8" Offset="1"/>
            </RadialGradientBrush>
          </Ellipse.Fill>
          <Ellipse.RenderTransform><ScaleTransform x:Name="CoreSize"/></Ellipse.RenderTransform>
        </Ellipse>
      </Grid>
      <StackPanel Grid.Column="1" Margin="8,2,0,0">
        <DockPanel LastChildFill="True">
          <TextBlock x:Name="Close" DockPanel.Dock="Right" Text="&#x2715;" FontSize="12" Foreground="#66FFFFFF" Background="Transparent" Padding="8,3,2,3" Cursor="Hand"/>
          <TextBlock x:Name="Status" Text="Symphony" FontSize="13" FontWeight="SemiBold" VerticalAlignment="Center"/>
        </DockPanel>
        <TextBlock x:Name="You" FontSize="13.5" Foreground="#8E9BB5" TextWrapping="Wrap" Margin="0,4,0,0" Visibility="Collapsed"/>
        <ScrollViewer x:Name="Scroll" MaxHeight="230" VerticalScrollBarVisibility="Hidden" Margin="0,6,0,0">
          <TextBlock x:Name="Reply" FontSize="17" Foreground="#F3F6FC" TextWrapping="Wrap" LineHeight="25"/>
        </ScrollViewer>
      </StackPanel>
    </Grid>
  </Grid>
</Window>
'@

$win = [Windows.Markup.XamlReader]::Load((New-Object System.Xml.XmlNodeReader $xaml))
$ui = @{}
foreach ($n in 'Aura','EdgeA','EdgeB','HaloIn','HaloOut','HaloSize','RingColor','RingTurn','CoreMid','CoreEdge','CoreSize','Close','Status','You','Scroll','Reply') { $ui[$n] = $win.FindName($n) }

$script:want = 0.0      # opacity the window is heading for
$script:mode = 'listen'
$script:clock = 0.0

function Set-Look($mode, $main, $deep) {
    $script:mode = $mode
    $c = [Windows.Media.ColorConverter]::ConvertFromString($main)
    $d = [Windows.Media.ColorConverter]::ConvertFromString($deep)
    foreach ($n in 'Aura','EdgeA','EdgeB','HaloIn','RingColor','CoreMid') { $ui[$n].Color = $c }
    $ui.HaloOut.Color = [Windows.Media.Color]::FromArgb(0, $c.R, $c.G, $c.B)
    $ui.CoreEdge.Color = $d
    $ui.Status.Foreground = New-Object Windows.Media.SolidColorBrush $c
}
function Set-Place {
    $a = [Windows.SystemParameters]::WorkArea
    $win.Left = $a.Right - $win.ActualWidth + 4
    $win.Top = $a.Bottom - $win.ActualHeight + 4 + 18 * (1 - $win.Opacity)
}
Set-Look 'listen' '#38BDF8' '#1D4ED8'
$ui.Close.Add_MouseLeftButtonUp({ Stop-Symphony })   # the X turns Symphony off completely
$win.Add_SizeChanged({ Set-Place })
$win.Add_Closing({ Stop-Symphony })

# A small glowing dot for the tray, drawn here so no icon file is needed
$bmp = New-Object System.Drawing.Bitmap 32, 32
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = 'AntiAlias'
$g.FillEllipse((New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(90, 56, 189, 248))), 1, 1, 30, 30)
$g.FillEllipse((New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(56, 189, 248))), 7, 7, 18, 18)
$g.Dispose()

$tray = New-Object System.Windows.Forms.NotifyIcon
$tray.Icon = [System.Drawing.Icon]::FromHandle($bmp.GetHicon())
$tray.Text = 'Symphony is starting'
$tray.Visible = $true
$menu = New-Object System.Windows.Forms.ContextMenuStrip
$stop = $menu.Items.Add('Stop recording')
$stop.Visible = $false
$stop.Add_Click({ [Console]::Out.WriteLine('STOP'); [Console]::Out.Flush() })
$off = $menu.Items.Add('Turn Symphony off')
$tray.ContextMenuStrip = $menu

$script:code = 0
$script:rec = $false
function Stop-Popup { $timer.Stop(); $win.Dispatcher.InvokeShutdown() }
# Exit code 10 tells the listener to stop too, which also turns off the microphone
function Stop-Symphony { $tray.Visible = $false; [Environment]::Exit(10) }
$off.Add_Click({ Stop-Symphony })

$utf8 = New-Object System.Text.UTF8Encoding($false)
$reader = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), $utf8)
$script:next = $reader.ReadLineAsync()
$keys = New-Object -ComObject WScript.Shell   # volume and play/pause keys

function Invoke-Line($line) {
    $cmd, $text = $line -split ' ', 2
    switch ($cmd) {
        'READY'  { $tray.Text = 'Symphony is listening for Hey Symphony'
                   $tray.ShowBalloonTip(4000, 'Symphony is ready', 'Just say "Hey Symphony".', 'None') }
        'SHOW'   { $ui.You.Visibility = 'Collapsed'; $ui.You.Text = ''
                   $ui.Reply.Text = 'How can I help?'
                   $script:want = 1.0
                   $win.Show(); $win.Topmost = $true; Set-Place }
        'HIDE'   { if ($script:rec) { $ui.Reply.Text = 'Recording this meeting'; $ui.Status.Text = 'Recording' } else { $script:want = 0.0 } }
        # While recording, the popup stays open so it is never a secret
        'REC'    { $script:rec = $text -ne 'off'
                   $stop.Visible = $script:rec
                   if ($script:rec) { $script:want = 1.0; $tray.Text = 'Symphony is recording a meeting'; $win.Show(); $win.Topmost = $true; Set-Place }
                   else { $tray.Text = 'Symphony is listening for Hey Symphony' } }
        'CLEAR'  { $ui.Reply.Text = '' }
        'KEYS'   { $code, $times = $text -split ' '
                   for ($i = 0; $i -lt [int]$times; $i++) { $keys.SendKeys([string][char][int]$code) } }
        'STATUS' { $ui.Status.Text = $text
                   if ($text -like 'Think*' -or $text -like 'Search*')     { Set-Look 'think' '#A78BFA' '#6D28D9' }
                   elseif ($text -like 'Speak*') { Set-Look 'speak' '#34D399' '#0F766E' }
                   else                          { Set-Look 'listen' '#38BDF8' '#1D4ED8' } }
        'YOU'    { $ui.You.Text = $text; $ui.You.Visibility = 'Visible'; $ui.Reply.Text = '' }
        'SAY'    { $ui.Reply.Text = ($ui.Reply.Text + ' ' + $text).Trim(); $ui.Scroll.ScrollToEnd() }
    }
}

$timer = New-Object System.Windows.Threading.DispatcherTimer
$timer.Interval = [TimeSpan]::FromMilliseconds(33)
$timer.Add_Tick({
    while ($script:next.IsCompleted) {
        $line = $script:next.Result
        if ($null -eq $line) { Stop-Popup; return }
        Invoke-Line $line
        $script:next = $reader.ReadLineAsync()
    }
    if (-not $win.IsVisible) { return }
    # fade and slide
    $gap = $script:want - $win.Opacity
    if ([Math]::Abs($gap) -gt 0.01) { $win.Opacity += $gap * 0.28; Set-Place }
    elseif ($script:want -eq 0) { $win.Opacity = 0; $win.Hide(); return }
    elseif ($win.Opacity -ne 1) { $win.Opacity = 1; Set-Place }
    # orb
    $script:clock += 0.033
    $t = $script:clock
    switch ($script:mode) {
        'think' { $beat = 0.5 + 0.5 * [Math]::Sin($t * 3); $turn = 9.0 }
        'speak' { $beat = 0.5 + 0.28 * [Math]::Sin($t * 9) + 0.22 * [Math]::Sin($t * 14.3); $turn = 2.5 }
        default { $beat = 0.5 + 0.5 * [Math]::Sin($t * 2.2); $turn = 1.2 }
    }
    $ui.RingTurn.Angle = ($ui.RingTurn.Angle + $turn) % 360
    $core = 0.88 + 0.2 * $beat;  $ui.CoreSize.ScaleX = $core; $ui.CoreSize.ScaleY = $core
    $halo = 0.85 + 0.35 * $beat; $ui.HaloSize.ScaleX = $halo; $ui.HaloSize.ScaleY = $halo
    $ui.Aura.Opacity = 0.3 + 0.3 * $beat
})
$timer.Start()
[Windows.Threading.Dispatcher]::Run()
$tray.Visible = $false
$tray.Dispose()
exit $script:code

using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace ShadowHeartsTools
{
    public class SetupWindow : Window
    {
        private const string ReleaseBaseUrl = "https://github.com/angelicrequiem/Shadow-Hearts/releases/latest/download/";
        private readonly string _defaultInstallDir = @"C:\Games\Shadow Hearts";
        private readonly string _voicePackRoot = @"C:\Users\angel\.gemini\antigravity\scratch\shadow-hearts-voice-pack";

        private TextBox _dirBox;
        private TextBox _isoBox;
        private CheckBox _chkCore;
        private CheckBox _chkVoices;
        private CheckBox _chkHdTex;
        private CheckBox _chkHdBg;
        private CheckBox _chkHdFmv;
        private CheckBox _chkDesktopShortcut;
        private ProgressBar _progress;
        private TextBlock _progressLabel;
        private TextBox _logBox;
        private Button _btnInstall;
        private Button _btnLaunch;

        public SetupWindow()
        {
            Title = "Shadow Hearts (2001) — Standalone Installer";
            Width = 820;
            Height = 620;
            WindowStartupLocation = WindowStartupLocation.CenterScreen;
            ResizeMode = ResizeMode.CanMinimize;
            Background = BrushFrom("#121014");
            Foreground = BrushFrom("#EAE3D2");
            FontFamily = new FontFamily("Segoe UI");
            Icon = LoadEmbeddedImage("shadow_hearts.ico");

            var shell = new Grid();
            shell.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(200) });
            shell.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });

            var sidebarBorder = new Border
            {
                BorderBrush = BrushFrom("#3B303A"),
                BorderThickness = new Thickness(0, 0, 1, 0),
                Background = BrushFrom("#0D0B0F")
            };
            var sideSrc = LoadEmbeddedImage("sidebar.png");
            if (sideSrc != null)
            {
                sidebarBorder.Child = new Image { Source = sideSrc, Stretch = Stretch.UniformToFill };
            }
            Grid.SetColumn(sidebarBorder, 0);
            shell.Children.Add(sidebarBorder);

            var root = new Grid();
            Grid.SetColumn(root, 1);
            shell.Children.Add(root);
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(96) });
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(64) });

            var header = new Border
            {
                Background = new LinearGradientBrush(
                    Color.FromRgb(42, 16, 22),
                    Color.FromRgb(18, 16, 20),
                    new Point(0, 0), new Point(1, 1)),
                BorderBrush = BrushFrom("#7A2B2E"),
                BorderThickness = new Thickness(0, 0, 0, 1),
                Padding = new Thickness(24, 16, 24, 14)
            };
            var hStack = new StackPanel();
            hStack.Children.Add(new TextBlock
            {
                Text = "SHADOW HEARTS SETUP",
                FontSize = 24,
                FontWeight = FontWeights.Bold,
                Foreground = BrushFrom("#E6C57A")
            });
            hStack.Children.Add(new TextBlock
            {
                Text = "Portable standalone installer — Core engine, AI Voices & HD Packs (bring your own PS2 ISO)",
                FontSize = 11.5,
                Foreground = BrushFrom("#B5A798"),
                Margin = new Thickness(0, 4, 0, 0)
            });
            header.Child = hStack;
            Grid.SetRow(header, 0);
            root.Children.Add(header);

            var body = new StackPanel { Margin = new Thickness(24, 12, 24, 10) };

            body.Children.Add(MakeFieldLabel("Install Folder (portable, no separate Nocturne required)"));
            body.Children.Add(MakeBrowseRow(out _dirBox, _defaultInstallDir, () =>
            {
                var dlg = new Microsoft.Win32.OpenFileDialog
                {
                    Title = "Select a file inside your desired install folder",
                    CheckFileExists = false,
                    FileName = "SelectFolder"
                };
                if (dlg.ShowDialog() == true)
                    _dirBox.Text = Path.GetDirectoryName(dlg.FileName) ?? _defaultInstallDir;
            }));

            body.Children.Add(MakeFieldLabel("Shadow Hearts (USA) PS2 ISO / Disc Image (required for first-time play)"));
            body.Children.Add(MakeBrowseRow(out _isoBox, "", () =>
            {
                var dlg = new Microsoft.Win32.OpenFileDialog
                {
                    Title = "Select Shadow Hearts (USA) PS2 ISO / CHD",
                    Filter = "PS2 Disc Images (*.iso;*.chd;*.bin)|*.iso;*.chd;*.bin|All Files (*.*)|*.*"
                };
                if (dlg.ShowDialog() == true)
                    _isoBox.Text = dlg.FileName;
            }));

            var card = new Border
            {
                Background = BrushFrom("#1A161E"),
                BorderBrush = BrushFrom("#3B303A"),
                BorderThickness = new Thickness(1),
                CornerRadius = new CornerRadius(6),
                Padding = new Thickness(16, 10, 16, 10),
                Margin = new Thickness(0, 2, 0, 10)
            };
            var cStack = new StackPanel();
            cStack.Children.Add(new TextBlock
            {
                Text = "COMPONENTS TO INSTALL / ENABLE",
                FontSize = 11,
                FontWeight = FontWeights.SemiBold,
                Foreground = BrushFrom("#E6C57A"),
                Margin = new Thickness(0, 0, 0, 6)
            });
            _chkCore = MakeCheck("Core Runtime Engine (ShadowHearts-Core.zip — nfg_ps2 + DLLs + game.dll)", true);
            _chkVoices = MakeCheck("AI Voice Pack (v1.1 Custom Main Cast + 80 NPCs, 411 MiB)", true);
            _chkHdTex = MakeCheck("HD Textures (UI 2D + World 3D, 2.2 GiB)", true);
            _chkHdBg = MakeCheck("Seamless 2x Field Backgrounds (450 maps, 1.1 GiB)", true);
            _chkHdFmv = MakeCheck("2x HD FMV Cutscenes (all 18 cutscenes, 2.0 GiB)", true);
            _chkDesktopShortcut = MakeCheck("Copy Launcher & Uninstaller to install folder + Desktop shortcut", true);
            cStack.Children.Add(_chkCore);
            cStack.Children.Add(_chkVoices);
            cStack.Children.Add(_chkHdTex);
            cStack.Children.Add(_chkHdBg);
            cStack.Children.Add(_chkHdFmv);
            cStack.Children.Add(_chkDesktopShortcut);
            card.Child = cStack;
            body.Children.Add(card);

            _progressLabel = new TextBlock
            {
                Text = "Idle",
                FontSize = 11,
                Foreground = BrushFrom("#B5A798"),
                Margin = new Thickness(0, 0, 0, 3)
            };
            body.Children.Add(_progressLabel);

            _progress = new ProgressBar
            {
                Height = 14,
                Minimum = 0,
                Maximum = 100,
                Value = 0,
                Background = BrushFrom("#1E1A22"),
                Foreground = BrushFrom("#E6C57A"),
                BorderBrush = BrushFrom("#3B303A"),
                Margin = new Thickness(0, 0, 0, 8)
            };
            body.Children.Add(_progress);

            _logBox = new TextBox
            {
                Height = 114,
                IsReadOnly = true,
                TextWrapping = TextWrapping.Wrap,
                VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
                Background = BrushFrom("#16131A"),
                Foreground = BrushFrom("#C7BDB0"),
                BorderBrush = BrushFrom("#3B303A"),
                FontFamily = new FontFamily("Consolas"),
                FontSize = 11,
                Padding = new Thickness(8, 6, 8, 6)
            };
            body.Children.Add(_logBox);

            Grid.SetRow(body, 1);
            root.Children.Add(body);

            var footer = new Border
            {
                Background = BrushFrom("#16121A"),
                BorderBrush = BrushFrom("#3B303A"),
                BorderThickness = new Thickness(0, 1, 0, 0),
                Padding = new Thickness(24, 12, 24, 12)
            };
            var fGrid = new Grid();
            fGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            fGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(140) });
            fGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(140) });

            _btnLaunch = MakeSecondaryButton("Open Launcher");
            _btnLaunch.IsEnabled = false;
            _btnLaunch.Margin = new Thickness(0, 0, 10, 0);
            _btnLaunch.Height = 38;
            _btnLaunch.Click += (s, e) => LaunchLauncher((_dirBox.Text ?? "").Trim());

            _btnInstall = new Button
            {
                Content = "INSTALL",
                Height = 38,
                FontSize = 13,
                FontWeight = FontWeights.Bold,
                Foreground = BrushFrom("#121014"),
                Background = BrushFrom("#E6C57A"),
                BorderThickness = new Thickness(0),
                Cursor = System.Windows.Input.Cursors.Hand
            };
            _btnInstall.Click += async (s, e) => await RunInstallAsync();

            Grid.SetColumn(_btnLaunch, 1);
            Grid.SetColumn(_btnInstall, 2);
            fGrid.Children.Add(_btnLaunch);
            fGrid.Children.Add(_btnInstall);
            footer.Child = fGrid;
            Grid.SetRow(footer, 2);
            root.Children.Add(footer);

            Content = shell;
            Log("Ready. Installs portable & standalone to C:\\Games\\Shadow Hearts (or any folder you pick).");
        }

        private void Log(string msg)
        {
            Dispatcher.Invoke(() =>
            {
                _logBox.AppendText(msg + Environment.NewLine);
                _logBox.ScrollToEnd();
            });
        }

        private void SetProgress(double pct, string label)
        {
            Dispatcher.Invoke(() =>
            {
                _progress.Value = Math.Max(0, Math.Min(100, pct));
                _progressLabel.Text = label;
            });
        }

        private async Task RunInstallAsync()
        {
            string installDir = (_dirBox.Text ?? "").Trim();
            string isoPath = (_isoBox.Text ?? "").Trim();
            string sh1Dir = Path.Combine(installDir, "games", "sh1");
            string keysIni = Path.Combine(sh1Dir, "keys.ini");
            bool doCore = _chkCore.IsChecked == true;
            bool doVoices = _chkVoices.IsChecked == true;
            bool doTex = _chkHdTex.IsChecked == true;
            bool doBg = _chkHdBg.IsChecked == true;
            bool doFmv = _chkHdFmv.IsChecked == true;
            bool doShortcut = _chkDesktopShortcut.IsChecked == true;

            _btnInstall.IsEnabled = false;
            SetProgress(2, "Preparing install...");

            await Task.Run(() =>
            {
                try
                {
                    ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
                    Directory.CreateDirectory(installDir);
                    Directory.CreateDirectory(sh1Dir);

                    if (doCore)
                    {
                        ExtractReleaseZip("ShadowHearts-Core.zip", installDir, "Core Runtime Engine", 5, 18);
                        string gameDll = Path.Combine(sh1Dir, "game.dll");
                        if (!File.Exists(gameDll))
                            Log("[WARN] game.dll missing after Core extraction: " + gameDll);
                        else
                            Log("[OK] Verified game.dll");
                    }

                    if (!string.IsNullOrEmpty(isoPath) && File.Exists(isoPath))
                    {
                        File.WriteAllText(Path.Combine(sh1Dir, "iso_path.txt"), isoPath);
                        Log("[OK] Registered PS2 disc image: " + isoPath);
                    }

                    if (doVoices)
                    {
                        string voicesDst = Path.Combine(sh1Dir, "mods", "voices");
                        if (Directory.Exists(voicesDst) && Directory.GetFiles(voicesDst, "*.mp3", SearchOption.AllDirectories).Length >= 5000)
                        {
                            Log("[OK] AI Voice Pack already installed at " + voicesDst);
                        }
                        else
                        {
                            string voiceZip = ResolveOrDownload("Shadow-Hearts-SH1-AI-Voice-Mod-v1.1-CustomMainCast.zip", 18, 32);
                            if (!string.IsNullOrEmpty(voiceZip))
                            {
                                SetProgress(32, "Extracting AI Voice Pack...");
                                Log("[..] Extracting AI Voice Pack...");
                                Directory.CreateDirectory(voicesDst);
                                using (var zip = ZipFile.OpenRead(voiceZip))
                                {
                                    foreach (var entry in zip.Entries)
                                    {
                                        if (string.IsNullOrEmpty(entry.Name)) continue;
                                        string fullName = entry.FullName.Replace('\\', '/');
                                        int idx = fullName.IndexOf("mods/voices/", StringComparison.OrdinalIgnoreCase);
                                        if (idx >= 0)
                                        {
                                            string rel = fullName.Substring(idx + "mods/voices/".Length);
                                            string outPath = Path.Combine(voicesDst, rel.Replace('/', Path.DirectorySeparatorChar));
                                            Directory.CreateDirectory(Path.GetDirectoryName(outPath));
                                            entry.ExtractToFile(outPath, true);
                                        }
                                    }
                                }
                                Log("[OK] AI Voice Pack extracted.");
                            }
                        }
                    }

                    if (doTex)
                    {
                        ExtractReleaseZip("ShadowHearts-HD-Textures-UI2D.zip", sh1Dir, "HD Textures (UI 2D)", 35, 45);
                        ExtractReleaseZip("ShadowHearts-HD-Textures-World3D.zip", sh1Dir, "HD Textures (World 3D)", 45, 60);
                    }

                    if (doBg)
                    {
                        ExtractReleaseZip("ShadowHearts-HD-Backgrounds-2x.zip", sh1Dir, "Seamless 2x Field Backgrounds", 60, 75);
                    }

                    if (doFmv)
                    {
                        ExtractReleaseZip("ShadowHearts-HD-FMVs-Part1.zip", sh1Dir, "2x HD FMVs (Part 1)", 75, 84);
                        ExtractReleaseZip("ShadowHearts-HD-FMVs-Part2.zip", sh1Dir, "2x HD FMVs (Part 2)", 84, 92);
                    }

                    SetProgress(93, "Writing keys.ini...");
                    var lines = File.Exists(keysIni) ? File.ReadAllLines(keysIni).ToList() : new List<string>();
                    UpdateIniToken(lines, "active_mods", "voices", doVoices);
                    UpdateIniToken(lines, "texture_packs", "SH1_HD_Pack", doTex);
                    UpdateIniToken(lines, "texture_packs", "SH1_HD_BG", doBg);
                    UpdateIniToken(lines, "video_packs", "SH1_HD_FMV", doFmv);
                    SetIniValue(lines, "hd_textures", (doTex || doBg) ? "on" : "off");
                    SetIniValue(lines, "hd_fmv", doFmv ? "on" : "off");
                    SetIniDefault(lines, "sharp_2d", "sharpest");
                    SetIniDefault(lines, "cas_sharpen", "35");
                    SetIniDefault(lines, "anisotropy", "16");
                    File.WriteAllLines(keysIni, lines);
                    Log("[OK] Configured " + keysIni);

                    if (doShortcut)
                    {
                        SetProgress(96, "Installing Launcher & Uninstaller...");
                        string launcherSrc = ResolveOrDownload("ShadowHearts_Launcher.exe", 96, 98);
                        if (!string.IsNullOrEmpty(launcherSrc))
                        {
                            string launcherDst = Path.Combine(installDir, "ShadowHearts_Launcher.exe");
                            if (!string.Equals(Path.GetFullPath(launcherSrc), Path.GetFullPath(launcherDst), StringComparison.OrdinalIgnoreCase))
                                File.Copy(launcherSrc, launcherDst, true);

                            string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                            string lnkPath = Path.Combine(desktop, "Shadow Hearts.lnk");
                            string ps = "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('" +
                                        lnkPath.Replace("'", "''") + "'); $s.TargetPath = '" +
                                        launcherDst.Replace("'", "''") + "'; $s.WorkingDirectory = '" +
                                        installDir.Replace("'", "''") + "'; $s.Save()";
                            var psi = new ProcessStartInfo("powershell.exe", "-NoProfile -Command \"" + ps + "\"")
                            {
                                CreateNoWindow = true,
                                UseShellExecute = false
                            };
                            Process.Start(psi).WaitForExit();
                            Log("[OK] Created Desktop shortcut: Shadow Hearts.lnk");
                        }

                        string uninstSrc = ResolveOrDownload("ShadowHearts_Uninstall.exe", 98, 99);
                        if (!string.IsNullOrEmpty(uninstSrc))
                        {
                            string uninstDst = Path.Combine(installDir, "ShadowHearts_Uninstall.exe");
                            if (!string.Equals(Path.GetFullPath(uninstSrc), Path.GetFullPath(uninstDst), StringComparison.OrdinalIgnoreCase))
                                File.Copy(uninstSrc, uninstDst, true);
                            Log("[OK] Installed ShadowHearts_Uninstall.exe");
                        }
                    }

                    SetProgress(100, "Complete!");
                    Dispatcher.Invoke(() =>
                    {
                        _btnLaunch.IsEnabled = true;
                        _btnInstall.IsEnabled = true;
                        _btnInstall.Content = "REINSTALL";
                    });
                    Log("[DONE] Standalone Shadow Hearts setup complete!");
                }
                catch (Exception ex)
                {
                    Log("[ERROR] " + ex.Message);
                    SetProgress(0, "Error — see log");
                    Dispatcher.Invoke(() => _btnInstall.IsEnabled = true);
                }
            });
        }

        private void ExtractReleaseZip(string zipName, string targetRoot, string label, double pctStart, double pctEnd)
        {
            double mid = pctStart + (pctEnd - pctStart) * 0.65;
            string zipPath = ResolveOrDownload(zipName, pctStart, mid);
            if (string.IsNullOrEmpty(zipPath)) return;
            SetProgress(mid, "Extracting " + label + "...");
            Log("[..] Extracting " + label + "...");
            using (var zip = ZipFile.OpenRead(zipPath))
            {
                int total = Math.Max(1, zip.Entries.Count);
                int done = 0;
                foreach (var entry in zip.Entries)
                {
                    done++;
                    if (string.IsNullOrEmpty(entry.Name)) continue;
                    string outPath = Path.Combine(targetRoot, entry.FullName.Replace('/', Path.DirectorySeparatorChar));
                    Directory.CreateDirectory(Path.GetDirectoryName(outPath));
                    entry.ExtractToFile(outPath, true);
                    if (done % 500 == 0 || done == total)
                    {
                        double p = mid + (pctEnd - mid) * (done / (double)total);
                        SetProgress(p, "Extracting " + label + " (" + done + "/" + total + ")");
                    }
                }
            }
            Log("[OK] Installed " + label + ".");
        }

        private string ResolveOrDownload(string fileName, double pctStart, double pctEnd)
        {
            string exeDir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
            string[] candidates = new[]
            {
                Path.Combine(exeDir, fileName),
                Path.Combine(_voicePackRoot, "dist", fileName)
            };
            foreach (var c in candidates)
            {
                if (File.Exists(c)) return c;
            }
            try
            {
                string tmp = Path.Combine(Path.GetTempPath(), fileName);
                Log("[..] Downloading " + fileName + "...");
                var sw = Stopwatch.StartNew();
                Exception dlError = null;
                using (var done = new ManualResetEventSlim(false))
                using (var wc = new WebClient())
                {
                    wc.Headers.Add("User-Agent", "ShadowHearts-Setup/1.2.0");
                    wc.DownloadProgressChanged += (s, e) =>
                    {
                        double mbDone = e.BytesReceived / 1048576.0;
                        double mbTot = e.TotalBytesToReceive > 0 ? e.TotalBytesToReceive / 1048576.0 : 0;
                        double spd = mbDone / Math.Max(0.1, sw.Elapsed.TotalSeconds);
                        double frac = e.TotalBytesToReceive > 0 ? (e.BytesReceived / (double)e.TotalBytesToReceive) : 0;
                        double p = pctStart + (pctEnd - pctStart) * frac;
                        string lbl = mbTot > 0
                            ? string.Format("Downloading {0}: {1:0.0} / {2:0.0} MiB ({3:0.0} MiB/s)", fileName, mbDone, mbTot, spd)
                            : string.Format("Downloading {0}: {1:0.0} MiB ({2:0.0} MiB/s)", fileName, mbDone, spd);
                        SetProgress(p, lbl);
                    };
                    wc.DownloadFileCompleted += (s, e) =>
                    {
                        dlError = e.Error;
                        done.Set();
                    };
                    wc.DownloadFileAsync(new Uri(ReleaseBaseUrl + fileName), tmp);
                    done.Wait();
                }
                if (dlError != null) throw dlError;
                Log("[OK] Downloaded " + fileName);
                return tmp;
            }
            catch (Exception ex)
            {
                Log("[WARN] Could not obtain " + fileName + ": " + ex.Message);
                return "";
            }
        }

        private void LaunchLauncher(string installDir)
        {
            string exe = Path.Combine(installDir, "ShadowHearts_Launcher.exe");
            if (!File.Exists(exe)) exe = Path.Combine(_voicePackRoot, "dist", "ShadowHearts_Launcher.exe");
            if (File.Exists(exe))
            {
                Process.Start(new ProcessStartInfo { FileName = exe, UseShellExecute = true, WorkingDirectory = Path.GetDirectoryName(exe) });
                Close();
            }
        }

        private static void SetIniDefault(List<string> lines, string key, string val)
        {
            foreach (var line in lines)
            {
                var t = line.Trim();
                if (t.StartsWith("#")) continue;
                int eq = t.IndexOf('=');
                if (eq > 0 && t.Substring(0, eq).Trim().Equals(key, StringComparison.OrdinalIgnoreCase))
                    return;
            }
            lines.Add(key + " = " + val);
        }

        private static void SetIniValue(List<string> lines, string key, string val)
        {
            for (int i = 0; i < lines.Count; i++)
            {
                var t = lines[i].Trim();
                if (t.StartsWith("#")) continue;
                int eq = t.IndexOf('=');
                if (eq > 0 && t.Substring(0, eq).Trim().Equals(key, StringComparison.OrdinalIgnoreCase))
                {
                    lines[i] = key + " = " + val;
                    return;
                }
            }
            lines.Add(key + " = " + val);
        }

        private static void UpdateIniToken(List<string> lines, string key, string token, bool enabled)
        {
            for (int i = 0; i < lines.Count; i++)
            {
                var t = lines[i].Trim();
                if (t.StartsWith("#")) continue;
                int eq = t.IndexOf('=');
                if (eq > 0 && t.Substring(0, eq).Trim().Equals(key, StringComparison.OrdinalIgnoreCase))
                {
                    var tokens = t.Substring(eq + 1)
                                  .Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries)
                                  .Select(x => x.Trim())
                                  .ToList();
                    tokens.RemoveAll(x => x.Equals(token, StringComparison.OrdinalIgnoreCase));
                    if (enabled) tokens.Add(token);
                    lines[i] = key + " = " + string.Join(",", tokens);
                    return;
                }
            }
            if (enabled) lines.Add(key + " = " + token);
        }

        private static TextBlock MakeFieldLabel(string text)
        {
            return new TextBlock
            {
                Text = text,
                FontSize = 11,
                Foreground = BrushFrom("#B5A798"),
                Margin = new Thickness(0, 0, 0, 4)
            };
        }

        private static Grid MakeBrowseRow(out TextBox box, string initial, Action onBrowse)
        {
            var g = new Grid { Margin = new Thickness(0, 0, 0, 10) };
            g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(86) });
            box = new TextBox
            {
                Text = initial,
                Background = BrushFrom("#1E1A22"),
                Foreground = BrushFrom("#EAE3D2"),
                BorderBrush = BrushFrom("#453B44"),
                Padding = new Thickness(8, 5, 8, 5),
                FontSize = 12
            };
            var btn = MakeSecondaryButton("Browse...");
            btn.Margin = new Thickness(8, 0, 0, 0);
            btn.Click += (s, e) => onBrowse();
            Grid.SetColumn(box, 0);
            Grid.SetColumn(btn, 1);
            g.Children.Add(box);
            g.Children.Add(btn);
            return g;
        }

        private static CheckBox MakeCheck(string text, bool checkedByDefault)
        {
            return new CheckBox
            {
                Content = text,
                IsChecked = checkedByDefault,
                Foreground = BrushFrom("#EAE3D2"),
                FontSize = 12,
                Margin = new Thickness(0, 2.5, 0, 2.5)
            };
        }

        private static Button MakeSecondaryButton(string text)
        {
            return new Button
            {
                Content = text,
                Height = 30,
                FontSize = 11.5,
                Foreground = BrushFrom("#EAE3D2"),
                Background = BrushFrom("#2A2430"),
                BorderBrush = BrushFrom("#4C404E"),
                BorderThickness = new Thickness(1),
                Cursor = System.Windows.Input.Cursors.Hand
            };
        }

        private static SolidColorBrush BrushFrom(string hex)
        {
            return (SolidColorBrush)new BrushConverter().ConvertFromString(hex);
        }

        private static ImageSource LoadEmbeddedImage(string resourceName)
        {
            try
            {
                var asm = Assembly.GetExecutingAssembly();
                using (var s = asm.GetManifestResourceStream(resourceName))
                {
                    if (s == null) return null;
                    var bmp = new BitmapImage();
                    bmp.BeginInit();
                    bmp.CacheOption = BitmapCacheOption.OnLoad;
                    bmp.StreamSource = s;
                    bmp.EndInit();
                    bmp.Freeze();
                    return bmp;
                }
            }
            catch { return null; }
        }
    }

    public static class SetupEntry
    {
        [STAThread]
        public static void Main()
        {
            var app = new Application();
            app.Run(new SetupWindow());
        }
    }
}

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace ShadowHeartsTools
{
    public class SetupWindow : Window
    {
        private readonly string _defaultNocturneDir = @"C:\Recomp Library\shadow-hearts-nocturne";
        private readonly string _voicePackRoot = @"C:\Users\angel\.gemini\antigravity\scratch\shadow-hearts-voice-pack";

        private TextBox _dirBox;
        private CheckBox _chkVoices;
        private CheckBox _chkHdTex;
        private CheckBox _chkHdBg;
        private CheckBox _chkHdFmv;
        private CheckBox _chkDesktopShortcut;
        private ProgressBar _progress;
        private TextBox _logBox;
        private Button _btnInstall;
        private Button _btnLaunch;

        public SetupWindow()
        {
            Title = "Shadow Hearts (2001) — Mod & HD Pack Installer";
            Width = 820;
            Height = 560;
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
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(100) });
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(66) });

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
                Text = "Installs & configures AI Voices, HD Textures, HD Field Backgrounds & HD FMVs",
                FontSize = 12,
                Foreground = BrushFrom("#B5A798"),
                Margin = new Thickness(0, 4, 0, 0)
            });
            header.Child = hStack;
            Grid.SetRow(header, 0);
            root.Children.Add(header);

            var body = new StackPanel { Margin = new Thickness(24, 16, 24, 12) };
            body.Children.Add(new TextBlock
            {
                Text = "Target Shadow Hearts: Nocturne Folder",
                FontSize = 11,
                Foreground = BrushFrom("#B5A798"),
                Margin = new Thickness(0, 0, 0, 4)
            });

            var dirRow = new Grid { Margin = new Thickness(0, 0, 0, 14) };
            dirRow.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            dirRow.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(86) });
            _dirBox = new TextBox
            {
                Text = _defaultNocturneDir,
                Background = BrushFrom("#1E1A22"),
                Foreground = BrushFrom("#EAE3D2"),
                BorderBrush = BrushFrom("#453B44"),
                Padding = new Thickness(8, 5, 8, 5),
                FontSize = 12
            };
            var btnBrowse = MakeSecondaryButton("Browse...");
            btnBrowse.Margin = new Thickness(8, 0, 0, 0);
            btnBrowse.Click += (s, e) =>
            {
                var dlg = new Microsoft.Win32.OpenFileDialog
                {
                    Title = "Select nfg_ps2.exe inside Shadow Hearts Nocturne",
                    Filter = "Nocturne Executable (nfg_ps2.exe)|nfg_ps2.exe|All Files (*.*)|*.*"
                };
                if (dlg.ShowDialog() == true)
                {
                    var p = Path.GetDirectoryName(dlg.FileName);
                    if (string.Equals(Path.GetFileName(p), "engine", StringComparison.OrdinalIgnoreCase))
                        p = Path.GetDirectoryName(p);
                    _dirBox.Text = p ?? _defaultNocturneDir;
                }
            };
            Grid.SetColumn(_dirBox, 0);
            Grid.SetColumn(btnBrowse, 1);
            dirRow.Children.Add(_dirBox);
            dirRow.Children.Add(btnBrowse);
            body.Children.Add(dirRow);

            var card = new Border
            {
                Background = BrushFrom("#1A161E"),
                BorderBrush = BrushFrom("#3B303A"),
                BorderThickness = new Thickness(1),
                CornerRadius = new CornerRadius(6),
                Padding = new Thickness(16, 12, 16, 12),
                Margin = new Thickness(0, 0, 0, 12)
            };
            var cStack = new StackPanel();
            cStack.Children.Add(new TextBlock
            {
                Text = "COMPONENTS TO INSTALL / ENABLE",
                FontSize = 11,
                FontWeight = FontWeights.SemiBold,
                Foreground = BrushFrom("#E6C57A"),
                Margin = new Thickness(0, 0, 0, 8)
            });
            _chkVoices = MakeCheck("AI Voice Pack (v1.1 Custom Main Cast + 80 NPCs)", true);
            _chkHdTex = MakeCheck("Enable HD Textures (SH1_HD_Pack)", true);
            _chkHdBg = MakeCheck("Enable Seamless 2x Field Backgrounds (SH1_HD_BG)", true);
            _chkHdFmv = MakeCheck("Enable 2x HD FMV Cutscenes (SH1_HD_FMV)", true);
            _chkDesktopShortcut = MakeCheck("Create Desktop shortcut for Shadow Hearts Launcher", true);
            cStack.Children.Add(_chkVoices);
            cStack.Children.Add(_chkHdTex);
            cStack.Children.Add(_chkHdBg);
            cStack.Children.Add(_chkHdFmv);
            cStack.Children.Add(_chkDesktopShortcut);
            card.Child = cStack;
            body.Children.Add(card);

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
                Height = 128,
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

            _btnLaunch = MakeSecondaryButton("Launch Game");
            _btnLaunch.IsEnabled = false;
            _btnLaunch.Margin = new Thickness(0, 0, 10, 0);
            _btnLaunch.Height = 38;
            _btnLaunch.Click += (s, e) => LaunchLauncher();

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
            Log("Ready. Select components and click INSTALL.");
        }

        private void Log(string msg)
        {
            Dispatcher.Invoke(() =>
            {
                _logBox.AppendText(msg + Environment.NewLine);
                _logBox.ScrollToEnd();
            });
        }

        private async Task RunInstallAsync()
        {
            string nocturneDir = (_dirBox.Text ?? "").Trim();
            string sh1Dir = Path.Combine(nocturneDir, "games", "sh1");
            string keysIni = Path.Combine(sh1Dir, "keys.ini");
            bool doVoices = _chkVoices.IsChecked == true;
            bool doTex = _chkHdTex.IsChecked == true;
            bool doBg = _chkHdBg.IsChecked == true;
            bool doFmv = _chkHdFmv.IsChecked == true;
            bool doShortcut = _chkDesktopShortcut.IsChecked == true;

            if (!Directory.Exists(sh1Dir))
            {
                MessageBox.Show("Shadow Hearts folder not found:\n" + sh1Dir, "Install Error", MessageBoxButton.OK, MessageBoxImage.Error);
                return;
            }

            _btnInstall.IsEnabled = false;
            _progress.Value = 5;

            await Task.Run(() =>
            {
                try
                {
                    if (doVoices)
                    {
                        string voicesDst = Path.Combine(sh1Dir, "mods", "voices");
                        string zipPath = Path.Combine(_voicePackRoot, "dist", "Shadow-Hearts-SH1-AI-Voice-Mod-v1.1-CustomMainCast.zip");
                        if (Directory.Exists(voicesDst) && Directory.GetFiles(voicesDst, "*.mp3", SearchOption.AllDirectories).Length >= 5000)
                        {
                            Log("[OK] AI Voice Pack already installed at " + voicesDst);
                        }
                        else if (File.Exists(zipPath))
                        {
                            Log("[..] Extracting AI Voice Pack from zip...");
                            Directory.CreateDirectory(voicesDst);
                            using (var zip = ZipFile.OpenRead(zipPath))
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
                        else
                        {
                            Log("[WARN] Voice zip not found at " + zipPath);
                        }
                    }

                    Dispatcher.Invoke(() => _progress.Value = 60);

                    if (File.Exists(keysIni))
                    {
                        var lines = File.ReadAllLines(keysIni).ToList();
                        UpdateIniToken(lines, "active_mods", "voices", doVoices);
                        UpdateIniToken(lines, "texture_packs", "SH1_HD_Pack", doTex);
                        UpdateIniToken(lines, "texture_packs", "SH1_HD_BG", doBg);
                        UpdateIniToken(lines, "video_packs", "SH1_HD_FMV", doFmv);
                        SetIniValue(lines, "hd_textures", (doTex || doBg) ? "on" : "off");
                        SetIniValue(lines, "hd_fmv", doFmv ? "on" : "off");
                        File.WriteAllLines(keysIni, lines);
                        Log("[OK] Updated " + keysIni);
                    }
                    else
                    {
                        Log("[WARN] keys.ini not found at " + keysIni);
                    }

                    Dispatcher.Invoke(() => _progress.Value = 85);

                    if (doShortcut)
                    {
                        string launcherExe = Path.Combine(_voicePackRoot, "dist", "ShadowHearts_Launcher.exe");
                        if (File.Exists(launcherExe))
                        {
                            string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                            string lnkPath = Path.Combine(desktop, "Shadow Hearts Launcher.lnk");
                            string ps = "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('" +
                                        lnkPath.Replace("'", "''") + "'); $s.TargetPath = '" +
                                        launcherExe.Replace("'", "''") + "'; $s.WorkingDirectory = '" +
                                        Path.GetDirectoryName(launcherExe).Replace("'", "''") + "'; $s.Save()";
                            var psi = new ProcessStartInfo("powershell.exe", "-NoProfile -Command \"" + ps + "\"")
                            {
                                CreateNoWindow = true,
                                UseShellExecute = false
                            };
                            Process.Start(psi).WaitForExit();
                            Log("[OK] Created Desktop shortcut: Shadow Hearts Launcher.lnk");
                        }
                    }

                    Dispatcher.Invoke(() =>
                    {
                        _progress.Value = 100;
                        _btnLaunch.IsEnabled = true;
                        _btnInstall.IsEnabled = true;
                        _btnInstall.Content = "REINSTALL";
                    });
                    Log("[DONE] Shadow Hearts setup complete!");
                }
                catch (Exception ex)
                {
                    Log("[ERROR] " + ex.Message);
                    Dispatcher.Invoke(() => _btnInstall.IsEnabled = true);
                }
            });
        }

        private void LaunchLauncher()
        {
            string launcherExe = Path.Combine(_voicePackRoot, "dist", "ShadowHearts_Launcher.exe");
            if (File.Exists(launcherExe))
            {
                Process.Start(new ProcessStartInfo { FileName = launcherExe, UseShellExecute = true });
                Close();
            }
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

        private static CheckBox MakeCheck(string text, bool checkedByDefault)
        {
            return new CheckBox
            {
                Content = text,
                IsChecked = checkedByDefault,
                Foreground = BrushFrom("#EAE3D2"),
                FontSize = 12,
                Margin = new Thickness(0, 3, 0, 3)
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

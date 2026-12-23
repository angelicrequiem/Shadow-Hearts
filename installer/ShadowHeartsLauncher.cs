using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace ShadowHeartsTools
{
    public class LauncherWindow : Window
    {
        private const string CurrentVersion = "1.2.0";
        private const string ReleasesApiUrl = "https://api.github.com/repos/angelicrequiem/Shadow-Hearts/releases/latest";
        private const string ReleasesPageUrl = "https://github.com/angelicrequiem/Shadow-Hearts/releases";

        private readonly string _defaultNocturneDir = ResolveDefaultInstallDir();

        private static string ResolveDefaultInstallDir()
        {
            string exeDir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
            if (File.Exists(Path.Combine(exeDir, "engine", "nfg_ps2.exe"))) return exeDir;
            if (Directory.Exists(@"C:\Games\Shadow Hearts")) return @"C:\Games\Shadow Hearts";
            return @"C:\Recomp Library\shadow-hearts-nocturne";
        }
        private readonly string _voicePackRoot = @"C:\Users\angel\.gemini\antigravity\scratch\shadow-hearts-voice-pack";

        private TextBox _dirBox;
        private CheckBox _chkVoices;
        private CheckBox _chkHdTex;
        private CheckBox _chkHdBg;
        private CheckBox _chkHdFmv;
        private CheckBox _chkVoiceLog;
        private TextBlock _statusVoices;
        private TextBlock _statusHdTex;
        private TextBlock _statusHdBg;
        private TextBlock _statusHdFmv;
        private TextBlock _statusFooter;

        private string NocturneDir { get { return (_dirBox.Text ?? "").Trim(); } }
        private string Sh1Dir { get { return Path.Combine(NocturneDir, "games", "sh1"); } }
        private string KeysIniPath { get { return Path.Combine(Sh1Dir, "keys.ini"); } }

        public LauncherWindow()
        {
            Title = "Shadow Hearts (2001) — Launcher";
            Width = 820;
            Height = 610;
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
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(108) });
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(68) });

            // Header banner
            var header = new Border
            {
                Background = new LinearGradientBrush(
                    Color.FromRgb(42, 16, 22),
                    Color.FromRgb(18, 16, 20),
                    new Point(0, 0), new Point(1, 1)),
                BorderBrush = BrushFrom("#7A2B2E"),
                BorderThickness = new Thickness(0, 0, 0, 1),
                Padding = new Thickness(24, 18, 24, 16)
            };
            var hStack = new StackPanel();
            hStack.Children.Add(new TextBlock
            {
                Text = "SHADOW HEARTS",
                FontSize = 26,
                FontWeight = FontWeights.Bold,
                Foreground = BrushFrom("#E6C57A")
            });
            hStack.Children.Add(new TextBlock
            {
                Text = "1913 AI Voice Mod & HD Pack Launcher  •  SLUS-20347 (Nocturne)",
                FontSize = 12,
                Foreground = BrushFrom("#B5A798"),
                Margin = new Thickness(0, 4, 0, 0)
            });
            header.Child = hStack;
            Grid.SetRow(header, 0);
            root.Children.Add(header);

            // Body
            var body = new StackPanel { Margin = new Thickness(24, 12, 24, 10) };

            // Install path row
            body.Children.Add(new TextBlock
            {
                Text = "Nocturne Directory",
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
            _dirBox.TextChanged += (s, e) => RefreshStatus();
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
                    RefreshStatus();
                }
            };
            Grid.SetColumn(_dirBox, 0);
            Grid.SetColumn(btnBrowse, 1);
            dirRow.Children.Add(_dirBox);
            dirRow.Children.Add(btnBrowse);
            body.Children.Add(dirRow);

            // Mod & HD Pack Toggles Card
            var card = new Border
            {
                Background = BrushFrom("#1A161E"),
                BorderBrush = BrushFrom("#3B303A"),
                BorderThickness = new Thickness(1),
                CornerRadius = new CornerRadius(6),
                Padding = new Thickness(16, 12, 16, 12),
                Margin = new Thickness(0, 0, 0, 14)
            };
            var cardStack = new StackPanel();
            cardStack.Children.Add(new TextBlock
            {
                Text = "ACTIVE MODS & HD PACKS",
                FontSize = 11,
                FontWeight = FontWeights.SemiBold,
                Foreground = BrushFrom("#E6C57A"),
                Margin = new Thickness(0, 0, 0, 10)
            });

            _chkVoices = MakeToggleRow(cardStack, "AI Voice Mod (Custom Main Cast + 80 NPCs)", out _statusVoices);
            _chkHdTex = MakeToggleRow(cardStack, "HD Textures (3D World + Menus + Dialogue Text)", out _statusHdTex);
            _chkHdBg = MakeToggleRow(cardStack, "HD Field Backgrounds (Seamless 2x MPS.PKB)", out _statusHdBg);
            _chkHdFmv = MakeToggleRow(cardStack, "HD FMV Cutscenes (2x Real-ESRGAN)", out _statusHdFmv);

            _chkVoices.Checked += (s, e) => SaveKeysIni();
            _chkVoices.Unchecked += (s, e) => SaveKeysIni();
            _chkHdTex.Checked += (s, e) => SaveKeysIni();
            _chkHdTex.Unchecked += (s, e) => SaveKeysIni();
            _chkHdBg.Checked += (s, e) => SaveKeysIni();
            _chkHdBg.Unchecked += (s, e) => SaveKeysIni();
            _chkHdFmv.Checked += (s, e) => SaveKeysIni();
            _chkHdFmv.Unchecked += (s, e) => SaveKeysIni();

            card.Child = cardStack;
            body.Children.Add(card);

            // Tools Row
            var toolsLabel = new TextBlock
            {
                Text = "TOOLS & MAINTENANCE",
                FontSize = 11,
                FontWeight = FontWeights.SemiBold,
                Foreground = BrushFrom("#B5A798"),
                Margin = new Thickness(0, 0, 0, 8)
            };
            body.Children.Add(toolsLabel);

            var toolsGrid = new UniformGridCompat();
            var t1 = MakeSecondaryButton("Upscale Backgrounds");
            t1.Click += (s, e) => RunCmd(Path.Combine(_voicePackRoot, "Upscale SH1 Backgrounds.cmd"));
            var t2 = MakeSecondaryButton("Upscale FMVs");
            t2.Click += (s, e) => RunCmd(Path.Combine(_voicePackRoot, "Upscale SH1 FMVs.cmd"));
            var t3 = MakeSecondaryButton("Reapply Voice Hook");
            t3.Click += (s, e) => RunCmd(Path.Combine(_voicePackRoot, "Reapply SH1 Voice Mod.cmd"));
            var t4 = MakeSecondaryButton("Open SH1 Folder");
            t4.Click += (s, e) => OpenFolder(Sh1Dir);
            toolsGrid.Add(t1);
            toolsGrid.Add(t2);
            toolsGrid.Add(t3);
            toolsGrid.Add(t4);
            body.Children.Add(toolsGrid);

            var btnUpdate = MakeSecondaryButton("Check for Updates");
            btnUpdate.Margin = new Thickness(0, 8, 0, 0);
            btnUpdate.Click += async (s, e) => await CheckForUpdatesAsync(false);
            body.Children.Add(btnUpdate);

            _chkVoiceLog = new CheckBox
            {
                Content = "Enable SH1_VOICE_LOG=1 debug logging on launch",
                Foreground = BrushFrom("#B5A798"),
                FontSize = 11,
                Margin = new Thickness(0, 10, 0, 0)
            };
            body.Children.Add(_chkVoiceLog);

            Grid.SetRow(body, 1);
            root.Children.Add(body);

            // Footer Play Bar
            var footer = new Border
            {
                Background = BrushFrom("#16121A"),
                BorderBrush = BrushFrom("#3B303A"),
                BorderThickness = new Thickness(0, 1, 0, 0),
                Padding = new Thickness(24, 12, 24, 12)
            };
            var fGrid = new Grid();
            fGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            fGrid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(180) });
            _statusFooter = new TextBlock
            {
                Text = "Ready",
                VerticalAlignment = VerticalAlignment.Center,
                Foreground = BrushFrom("#A89C90"),
                FontSize = 12
            };
            var btnPlay = new Button
            {
                Content = "PLAY SHADOW HEARTS",
                Height = 40,
                FontSize = 13,
                FontWeight = FontWeights.Bold,
                Foreground = BrushFrom("#121014"),
                Background = BrushFrom("#E6C57A"),
                BorderThickness = new Thickness(0),
                Cursor = System.Windows.Input.Cursors.Hand
            };
            btnPlay.Click += (s, e) => LaunchGame();
            Grid.SetColumn(_statusFooter, 0);
            Grid.SetColumn(btnPlay, 1);
            fGrid.Children.Add(_statusFooter);
            fGrid.Children.Add(btnPlay);
            footer.Child = fGrid;
            Grid.SetRow(footer, 2);
            root.Children.Add(footer);

            Content = shell;
            RefreshStatus();
            Loaded += async (s, e) => await CheckForUpdatesAsync(true);
        }

        private bool _loadingIni = false;

        private void RefreshStatus()
        {
            _loadingIni = true;
            try
            {
                _statusVoices.Text = Directory.Exists(Path.Combine(Sh1Dir, "mods", "voices")) ? "Installed" : "Not found";
                _statusHdTex.Text = Directory.Exists(Path.Combine(Sh1Dir, "texture_packs", "SH1_HD_Pack")) ? "Installed" : "Not found";
                _statusHdBg.Text = Directory.Exists(Path.Combine(Sh1Dir, "texture_packs", "SH1_HD_BG")) ? "Installed" : "Not found";
                var fmvDir = Path.Combine(Sh1Dir, "video_packs", "SH1_HD_FMV");
                if (Directory.Exists(fmvDir))
                {
                    int n = Directory.GetFiles(fmvDir, "*.mp4").Length;
                    _statusHdFmv.Text = n + " / 18 FMVs";
                }
                else
                {
                    _statusHdFmv.Text = "Not found";
                }

                if (File.Exists(KeysIniPath))
                {
                    var lines = File.ReadAllLines(KeysIniPath);
                    string activeMods = GetIniVal(lines, "active_mods");
                    string texPacks = GetIniVal(lines, "texture_packs");
                    string vidPacks = GetIniVal(lines, "video_packs");

                    _chkVoices.IsChecked = HasToken(activeMods, "voices");
                    _chkHdTex.IsChecked = HasToken(texPacks, "SH1_HD_Pack");
                    _chkHdBg.IsChecked = HasToken(texPacks, "SH1_HD_BG");
                    _chkHdFmv.IsChecked = HasToken(vidPacks, "SH1_HD_FMV");
                    _statusFooter.Text = "Loaded keys.ini";
                }
                else
                {
                    _statusFooter.Text = "keys.ini not found";
                }
            }
            catch (Exception ex)
            {
                _statusFooter.Text = "Error: " + ex.Message;
            }
            finally
            {
                _loadingIni = false;
            }
        }

        private void SaveKeysIni()
        {
            if (_loadingIni || !File.Exists(KeysIniPath)) return;
            try
            {
                var lines = File.ReadAllLines(KeysIniPath).ToList();
                UpdateIniToken(lines, "active_mods", "voices", _chkVoices.IsChecked == true);
                UpdateIniToken(lines, "texture_packs", "SH1_HD_Pack", _chkHdTex.IsChecked == true);
                UpdateIniToken(lines, "texture_packs", "SH1_HD_BG", _chkHdBg.IsChecked == true);
                UpdateIniToken(lines, "video_packs", "SH1_HD_FMV", _chkHdFmv.IsChecked == true);
                File.WriteAllLines(KeysIniPath, lines);
                _statusFooter.Text = "Saved settings to keys.ini";
            }
            catch (Exception ex)
            {
                _statusFooter.Text = "Save failed: " + ex.Message;
            }
        }

        private void LaunchGame()
        {
            SaveKeysIni();
            string nocturneExe = Path.Combine(NocturneDir, "Shadow Hearts Nocturne.exe");
            string engineDir = Path.Combine(NocturneDir, "engine");
            string nfgExe = Path.Combine(engineDir, "nfg_ps2.exe");

            if (!File.Exists(nocturneExe) && !File.Exists(nfgExe))
            {
                MessageBox.Show("Could not find:\n" + nfgExe, "Nocturne Not Found", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }
            try
            {
                string fileName;
                string args;
                if (File.Exists(nocturneExe))
                {
                    fileName = nocturneExe;
                    args = "--play sh1";
                }
                else
                {
                    fileName = nfgExe;
                    string gameDll = Path.Combine(Sh1Dir, "game.dll");
                    if (!File.Exists(gameDll))
                    {
                        MessageBox.Show("Missing compiled game module:\n" + gameDll, "Missing game.dll", MessageBoxButton.OK, MessageBoxImage.Warning);
                        return;
                    }
                    string memcard = Path.Combine(Sh1Dir, "memcard.ps2");
                    args = "--game sh1 --game-dll \"" + gameDll + "\" --game-dir \"" + Sh1Dir + "\" --memcard \"" + memcard + "\" --window";
                    string isoFile = Path.Combine(Sh1Dir, "iso_path.txt");
                    string discPath = File.Exists(isoFile) ? File.ReadAllText(isoFile).Trim() : "";
                    if (!string.IsNullOrEmpty(discPath) && (File.Exists(discPath) || Directory.Exists(discPath)))
                        args += " --disc \"" + discPath + "\"";
                }

                var psi = new ProcessStartInfo
                {
                    FileName = fileName,
                    Arguments = args,
                    WorkingDirectory = NocturneDir,
                    UseShellExecute = false
                };
                string curPath = psi.EnvironmentVariables["PATH"] ?? "";
                psi.EnvironmentVariables["PATH"] = NocturneDir + ";" + engineDir + ";" + curPath;
                if (_chkVoiceLog.IsChecked == true)
                {
                    psi.EnvironmentVariables["SH1_VOICE_LOG"] = "1";
                }
                Process.Start(psi);
                _statusFooter.Text = "Launched Shadow Hearts!";
            }
            catch (Exception ex)
            {
                MessageBox.Show("Failed to launch game:\n" + ex.Message, "Launch Error", MessageBoxButton.OK, MessageBoxImage.Error);
            }
        }

        private void RunCmd(string path)
        {
            if (!File.Exists(path))
            {
                MessageBox.Show("Tool not found:\n" + path, "Missing Tool", MessageBoxButton.OK, MessageBoxImage.Information);
                return;
            }
            Process.Start(new ProcessStartInfo { FileName = path, UseShellExecute = true, WorkingDirectory = Path.GetDirectoryName(path) });
        }

        private async Task CheckForUpdatesAsync(bool silentIfUpToDate)
        {
            if (!silentIfUpToDate)
                _statusFooter.Text = "Checking GitHub for updates...";

            await Task.Run(() =>
            {
                try
                {
                    ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
                    string json;
                    using (var wc = new WebClient())
                    {
                        wc.Headers.Add("User-Agent", "ShadowHearts-Launcher/" + CurrentVersion);
                        wc.Headers.Add("Accept", "application/vnd.github+json");
                        json = wc.DownloadString(ReleasesApiUrl);
                    }

                    var tagMatch = Regex.Match(json, "\"tag_name\"\\s*:\\s*\"([^\"]+)\"");
                    var urlMatch = Regex.Match(json, "\"html_url\"\\s*:\\s*\"([^\"]+)\"");
                    var exeMatch = Regex.Match(json, "\"browser_download_url\"\\s*:\\s*\"([^\"]*ShadowHearts_Launcher\\.exe)\"");

                    string latestTag = tagMatch.Success ? tagMatch.Groups[1].Value.TrimStart('v', 'V') : "";
                    string htmlUrl = urlMatch.Success ? urlMatch.Groups[1].Value : ReleasesPageUrl;
                    string exeUrl = exeMatch.Success ? exeMatch.Groups[1].Value : "";

                    if (string.IsNullOrEmpty(latestTag))
                    {
                        Dispatcher.Invoke(() => { if (!silentIfUpToDate) _statusFooter.Text = "No release tag found"; });
                        return;
                    }

                    Version curVer, latVer;
                    bool isNewer = false;
                    if (Version.TryParse(CurrentVersion, out curVer) && Version.TryParse(latestTag, out latVer))
                        isNewer = latVer > curVer;
                    else
                        isNewer = !string.Equals(latestTag, CurrentVersion, StringComparison.OrdinalIgnoreCase);

                    if (!isNewer)
                    {
                        Dispatcher.Invoke(() =>
                        {
                            _statusFooter.Text = "Up to date (v" + CurrentVersion + ")";
                            if (!silentIfUpToDate)
                                MessageBox.Show("You are on the latest version (v" + CurrentVersion + ").", "No Updates Found", MessageBoxButton.OK, MessageBoxImage.Information);
                        });
                        return;
                    }

                    Dispatcher.Invoke(() =>
                    {
                        _statusFooter.Text = "Update available: v" + latestTag;
                        var res = MessageBox.Show(
                            "A new version (v" + latestTag + ") is available!\nCurrent version: v" + CurrentVersion + "\n\n" +
                            (string.IsNullOrEmpty(exeUrl)
                                ? "Open the GitHub Releases page to download?"
                                : "Download and auto-update ShadowHearts_Launcher.exe now?"),
                            "Update Available",
                            MessageBoxButton.YesNo,
                            MessageBoxImage.Information);

                        if (res != MessageBoxResult.Yes) return;

                        if (string.IsNullOrEmpty(exeUrl))
                        {
                            Process.Start(new ProcessStartInfo { FileName = htmlUrl, UseShellExecute = true });
                            return;
                        }

                        try
                        {
                            string currentExe = Assembly.GetExecutingAssembly().Location;
                            string newExe = currentExe + ".new";
                            _statusFooter.Text = "Downloading v" + latestTag + "...";
                            using (var wc = new WebClient())
                            {
                                wc.Headers.Add("User-Agent", "ShadowHearts-Launcher/" + CurrentVersion);
                                wc.DownloadFile(exeUrl, newExe);
                            }
                            string cmdArgs = "/c ping 127.0.0.1 -n 2 > nul & move /y \"" + newExe + "\" \"" + currentExe + "\" > nul & start \"\" \"" + currentExe + "\"";
                            Process.Start(new ProcessStartInfo("cmd.exe", cmdArgs)
                            {
                                CreateNoWindow = true,
                                UseShellExecute = false
                            });
                            Application.Current.Shutdown();
                        }
                        catch (Exception dlEx)
                        {
                            MessageBox.Show("Auto-update failed:\n" + dlEx.Message + "\n\nOpening release page instead.", "Update Error", MessageBoxButton.OK, MessageBoxImage.Warning);
                            Process.Start(new ProcessStartInfo { FileName = htmlUrl, UseShellExecute = true });
                        }
                    });
                }
                catch (Exception ex)
                {
                    Dispatcher.Invoke(() =>
                    {
                        if (!silentIfUpToDate)
                            _statusFooter.Text = "Update check failed: " + ex.Message;
                    });
                }
            });
        }

        private void OpenFolder(string path)
        {
            if (Directory.Exists(path))
                Process.Start(new ProcessStartInfo { FileName = path, UseShellExecute = true });
        }

        private static string GetIniVal(string[] lines, string key)
        {
            foreach (var line in lines)
            {
                var t = line.Trim();
                if (t.StartsWith("#")) continue;
                int eq = t.IndexOf('=');
                if (eq > 0 && t.Substring(0, eq).Trim().Equals(key, StringComparison.OrdinalIgnoreCase))
                    return t.Substring(eq + 1).Trim();
            }
            return "";
        }

        private static bool HasToken(string csv, string token)
        {
            return csv.Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries)
                      .Select(x => x.Trim())
                      .Any(x => x.Equals(token, StringComparison.OrdinalIgnoreCase));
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

        private static CheckBox MakeToggleRow(StackPanel parent, string label, out TextBlock status)
        {
            var g = new Grid { Margin = new Thickness(0, 4, 0, 4) };
            g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(110) });
            var cb = new CheckBox
            {
                Content = label,
                Foreground = BrushFrom("#EAE3D2"),
                FontSize = 12.5,
                VerticalContentAlignment = VerticalAlignment.Center
            };
            status = new TextBlock
            {
                Text = "-",
                HorizontalAlignment = HorizontalAlignment.Right,
                VerticalAlignment = VerticalAlignment.Center,
                Foreground = BrushFrom("#A89C90"),
                FontSize = 11.5
            };
            Grid.SetColumn(cb, 0);
            Grid.SetColumn(status, 1);
            g.Children.Add(cb);
            g.Children.Add(status);
            parent.Children.Add(g);
            return cb;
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

        private class UniformGridCompat : System.Windows.Controls.Primitives.UniformGrid
        {
            public UniformGridCompat() { Columns = 2; Rows = 2; }
            public void Add(UIElement el)
            {
                var fe = el as FrameworkElement;
                if (fe != null) fe.Margin = new Thickness(0, 0, 6, 6);
                Children.Add(el);
            }
        }
    }

    public static class LauncherEntry
    {
        [STAThread]
        public static void Main()
        {
            var app = new Application();
            app.Run(new LauncherWindow());
        }
    }
}

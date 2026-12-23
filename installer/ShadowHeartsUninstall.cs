using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace ShadowHeartsTools
{
    public class UninstallWindow : Window
    {
        private TextBox _dirBox;
        private CheckBox _chkVoices;
        private CheckBox _chkHdTex;
        private CheckBox _chkHdBg;
        private CheckBox _chkHdFmv;
        private CheckBox _chkCleanIni;
        private CheckBox _chkShortcut;
        private CheckBox _chkEngine;
        private TextBox _logBox;
        private Button _btnUninstall;

        public UninstallWindow()
        {
            Title = "Shadow Hearts (2001) — Uninstaller";
            Width = 600;
            Height = 520;
            WindowStartupLocation = WindowStartupLocation.CenterScreen;
            ResizeMode = ResizeMode.CanMinimize;
            Background = BrushFrom("#121014");
            Foreground = BrushFrom("#EAE3D2");
            FontFamily = new FontFamily("Segoe UI");
            Icon = LoadEmbeddedImage("shadow_hearts.ico");

            var root = new Grid();
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(86) });
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
            root.RowDefinitions.Add(new RowDefinition { Height = new GridLength(62) });

            var header = new Border
            {
                Background = new LinearGradientBrush(Color.FromRgb(42, 16, 22), Color.FromRgb(18, 16, 20), new Point(0, 0), new Point(1, 1)),
                BorderBrush = BrushFrom("#7A2B2E"),
                BorderThickness = new Thickness(0, 0, 0, 1),
                Padding = new Thickness(24, 16, 24, 14)
            };
            var hStack = new StackPanel();
            hStack.Children.Add(new TextBlock { Text = "SHADOW HEARTS UNINSTALL", FontSize = 22, FontWeight = FontWeights.Bold, Foreground = BrushFrom("#E6C57A") });
            hStack.Children.Add(new TextBlock { Text = "Removes selected mods & HD packs (your saves & memory card are preserved)", FontSize = 11.5, Foreground = BrushFrom("#B5A798"), Margin = new Thickness(0, 3, 0, 0) });
            header.Child = hStack;
            Grid.SetRow(header, 0);
            root.Children.Add(header);

            var body = new StackPanel { Margin = new Thickness(24, 14, 24, 10) };
            body.Children.Add(new TextBlock { Text = "Install Folder", FontSize = 11, Foreground = BrushFrom("#B5A798"), Margin = new Thickness(0, 0, 0, 4) });

            var dirRow = new Grid { Margin = new Thickness(0, 0, 0, 12) };
            dirRow.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            dirRow.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(86) });
            _dirBox = new TextBox
            {
                Text = ResolveDefaultDir(),
                Background = BrushFrom("#1E1A22"),
                Foreground = BrushFrom("#EAE3D2"),
                BorderBrush = BrushFrom("#453B44"),
                Padding = new Thickness(8, 5, 8, 5),
                FontSize = 12
            };
            var btnBrowse = new Button
            {
                Content = "Browse...",
                Height = 30,
                Margin = new Thickness(8, 0, 0, 0),
                Foreground = BrushFrom("#EAE3D2"),
                Background = BrushFrom("#2A2430"),
                BorderBrush = BrushFrom("#4C404E")
            };
            btnBrowse.Click += (s, e) =>
            {
                var dlg = new Microsoft.Win32.OpenFileDialog { Title = "Select a file inside your Shadow Hearts folder", CheckFileExists = false, FileName = "SelectFolder" };
                if (dlg.ShowDialog() == true) _dirBox.Text = Path.GetDirectoryName(dlg.FileName) ?? _dirBox.Text;
            };
            Grid.SetColumn(_dirBox, 0);
            Grid.SetColumn(btnBrowse, 1);
            dirRow.Children.Add(_dirBox);
            dirRow.Children.Add(btnBrowse);
            body.Children.Add(dirRow);

            var card = new Border { Background = BrushFrom("#1A161E"), BorderBrush = BrushFrom("#3B303A"), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(6), Padding = new Thickness(14, 10, 14, 10), Margin = new Thickness(0, 0, 0, 12) };
            var cStack = new StackPanel();
            _chkVoices = MakeCheck("Remove AI Voice Pack (games\\sh1\\mods\\voices)", true);
            _chkHdTex = MakeCheck("Remove HD Textures (SH1_HD_Pack)", true);
            _chkHdBg = MakeCheck("Remove HD Field Backgrounds (SH1_HD_BG)", true);
            _chkHdFmv = MakeCheck("Remove HD FMV Cutscenes (SH1_HD_FMV)", true);
            _chkCleanIni = MakeCheck("Clear mod & HD pack entries in keys.ini", true);
            _chkShortcut = MakeCheck("Remove Desktop shortcuts", true);
            _chkEngine = MakeCheck("Remove standalone engine\\ & Launcher (saves kept)", false);
            cStack.Children.Add(_chkVoices);
            cStack.Children.Add(_chkHdTex);
            cStack.Children.Add(_chkHdBg);
            cStack.Children.Add(_chkHdFmv);
            cStack.Children.Add(_chkCleanIni);
            cStack.Children.Add(_chkShortcut);
            cStack.Children.Add(_chkEngine);
            card.Child = cStack;
            body.Children.Add(card);

            _logBox = new TextBox
            {
                Height = 110,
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

            var footer = new Border { Background = BrushFrom("#16121A"), BorderBrush = BrushFrom("#3B303A"), BorderThickness = new Thickness(0, 1, 0, 0), Padding = new Thickness(24, 12, 24, 12) };
            _btnUninstall = new Button
            {
                Content = "UNINSTALL SELECTED",
                Width = 180,
                Height = 36,
                HorizontalAlignment = HorizontalAlignment.Right,
                FontWeight = FontWeights.Bold,
                Foreground = BrushFrom("#EAE3D2"),
                Background = BrushFrom("#8C262B"),
                BorderThickness = new Thickness(0)
            };
            _btnUninstall.Click += async (s, e) => await RunUninstallAsync();
            footer.Child = _btnUninstall;
            Grid.SetRow(footer, 2);
            root.Children.Add(footer);

            Content = root;
            Log("Ready. Select items to remove (memcard.ps2 and save states are never touched).");
        }

        private void Log(string msg)
        {
            Dispatcher.Invoke(() => { _logBox.AppendText(msg + Environment.NewLine); _logBox.ScrollToEnd(); });
        }

        private async Task RunUninstallAsync()
        {
            string dir = (_dirBox.Text ?? "").Trim();
            string sh1Dir = Path.Combine(dir, "games", "sh1");
            if (MessageBox.Show("Remove the selected Shadow Hearts files from:\n" + dir + "\n\nSaves and memory cards will be kept.", "Confirm Uninstall", MessageBoxButton.YesNo, MessageBoxImage.Warning) != MessageBoxResult.Yes)
                return;

            bool rmVoices = _chkVoices.IsChecked == true;
            bool rmTex = _chkHdTex.IsChecked == true;
            bool rmBg = _chkHdBg.IsChecked == true;
            bool rmFmv = _chkHdFmv.IsChecked == true;
            bool cleanIni = _chkCleanIni.IsChecked == true;
            bool rmShortcut = _chkShortcut.IsChecked == true;
            bool rmEngine = _chkEngine.IsChecked == true;

            _btnUninstall.IsEnabled = false;
            await Task.Run(() =>
            {
                try
                {
                    if (rmVoices) TryDeleteDir(Path.Combine(sh1Dir, "mods", "voices"));
                    if (rmTex) TryDeleteDir(Path.Combine(sh1Dir, "texture_packs", "SH1_HD_Pack"));
                    if (rmBg) TryDeleteDir(Path.Combine(sh1Dir, "texture_packs", "SH1_HD_BG"));
                    if (rmFmv) TryDeleteDir(Path.Combine(sh1Dir, "video_packs", "SH1_HD_FMV"));
                    if (cleanIni)
                    {
                        string ini = Path.Combine(sh1Dir, "keys.ini");
                        if (File.Exists(ini))
                        {
                            var lines = File.ReadAllLines(ini).ToList();
                            RemoveIniToken(lines, "active_mods", "voices");
                            RemoveIniToken(lines, "texture_packs", "SH1_HD_Pack");
                            RemoveIniToken(lines, "texture_packs", "SH1_HD_BG");
                            RemoveIniToken(lines, "video_packs", "SH1_HD_FMV");
                            File.WriteAllLines(ini, lines);
                            Log("[OK] Cleaned " + ini);
                        }
                    }
                    if (rmShortcut)
                    {
                        string desk = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                        foreach (var name in new[] { "Shadow Hearts.lnk", "Shadow Hearts Launcher.lnk" })
                        {
                            string p = Path.Combine(desk, name);
                            if (File.Exists(p)) { File.Delete(p); Log("[OK] Removed " + p); }
                        }
                    }
                    if (rmEngine)
                    {
                        TryDeleteDir(Path.Combine(dir, "engine"));
                        string lx = Path.Combine(dir, "ShadowHearts_Launcher.exe");
                        if (File.Exists(lx)) { File.Delete(lx); Log("[OK] Removed " + lx); }
                    }
                    Log("[DONE] Uninstall complete.");
                }
                catch (Exception ex) { Log("[ERROR] " + ex.Message); }
                finally { Dispatcher.Invoke(() => _btnUninstall.IsEnabled = true); }
            });
        }

        private void TryDeleteDir(string path)
        {
            if (Directory.Exists(path)) { Directory.Delete(path, true); Log("[OK] Deleted " + path); }
            else Log("[SKIP] Not found: " + path);
        }

        private static void RemoveIniToken(List<string> lines, string key, string token)
        {
            for (int i = 0; i < lines.Count; i++)
            {
                var t = lines[i].Trim();
                if (t.StartsWith("#")) continue;
                int eq = t.IndexOf('=');
                if (eq > 0 && t.Substring(0, eq).Trim().Equals(key, StringComparison.OrdinalIgnoreCase))
                {
                    var tokens = t.Substring(eq + 1).Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries).Select(x => x.Trim()).Where(x => !x.Equals(token, StringComparison.OrdinalIgnoreCase)).ToList();
                    lines[i] = key + " = " + string.Join(",", tokens);
                    return;
                }
            }
        }

        private static string ResolveDefaultDir()
        {
            string exeDir = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
            if (Directory.Exists(Path.Combine(exeDir, "games", "sh1"))) return exeDir;
            if (Directory.Exists(@"C:\Games\Shadow Hearts")) return @"C:\Games\Shadow Hearts";
            return @"C:\Recomp Library\shadow-hearts-nocturne";
        }

        private static CheckBox MakeCheck(string text, bool isChecked)
        {
            return new CheckBox { Content = text, IsChecked = isChecked, Foreground = BrushFrom("#EAE3D2"), FontSize = 12, Margin = new Thickness(0, 2.5, 0, 2.5) };
        }

        private static SolidColorBrush BrushFrom(string hex) { return (SolidColorBrush)new BrushConverter().ConvertFromString(hex); }

        private static ImageSource LoadEmbeddedImage(string resourceName)
        {
            try
            {
                using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(resourceName))
                {
                    if (s == null) return null;
                    var bmp = new BitmapImage();
                    bmp.BeginInit(); bmp.CacheOption = BitmapCacheOption.OnLoad; bmp.StreamSource = s; bmp.EndInit(); bmp.Freeze();
                    return bmp;
                }
            }
            catch { return null; }
        }
    }

    public static class UninstallEntry
    {
        [STAThread]
        public static void Main() { new Application().Run(new UninstallWindow()); }
    }
}

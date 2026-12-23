using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;
using System.Threading;

internal static class Setup
{
    private static void Extract(string target)
    {
        if (Directory.Exists(target) || File.Exists(target))
            throw new IOException("Choose a new installation folder.");
        Directory.CreateDirectory(Path.GetDirectoryName(target));
        Directory.CreateDirectory(target);
        try
        {
            using (Stream data = Assembly.GetExecutingAssembly().GetManifestResourceStream("DeskBuddy.payload.zip"))
            using (ZipArchive archive = new ZipArchive(data, ZipArchiveMode.Read))
                archive.ExtractToDirectory(target);
        }
        catch
        {
            // Only remove the newly created installation folder on failure.
            try { Directory.Delete(target, true); } catch (IOException) { }
            throw;
        }
    }

    private static void CreateShortcut(string target, string desktop)
    {
        string icon = Path.Combine(target, "DeskBuddy.ico");
        using (Stream source = Assembly.GetExecutingAssembly().GetManifestResourceStream("DeskBuddy.icon"))
        using (FileStream output = File.Create(icon))
            source.CopyTo(output);

        string launcher = Path.Combine(target, "launch_desktop_buddy.py");
        string pythonw = Path.Combine(target, "runtime", "pythonw.exe");
        if (!File.Exists(launcher) || !File.Exists(pythonw))
            throw new IOException("DeskBuddy's launcher could not be found.");
        if (!Directory.Exists(desktop))
            throw new IOException("The Windows desktop folder could not be found.");

        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic shortcut = shell.CreateShortcut(Path.Combine(desktop, "DeskBuddy.lnk"));
        shortcut.TargetPath = pythonw;
        shortcut.Arguments = "\"" + launcher + "\"";
        shortcut.WorkingDirectory = target;
        shortcut.IconLocation = icon + ",0";
        shortcut.Description = "Start your DeskBuddy desktop companion";
        shortcut.Save();
    }

    private static void ValidateBundle(string target)
    {
        if (!File.Exists(Path.Combine(target, "launch_desktop_buddy.py")) ||
            !File.Exists(Path.Combine(target, "runtime", "pythonw.exe")) ||
            !File.Exists(Path.Combine(target, "desktop_buddy", "__main__.py")))
            throw new IOException("The installation bundle is incomplete.");
    }

    private static bool IsBuddyRunning(string root)
    {
        foreach (string name in new string[] { "pythonw", "python" })
            foreach (Process process in Process.GetProcessesByName(name))
                using (process)
                    try
                    {
                        string path = process.MainModule.FileName;
                        if (path.StartsWith(root + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                            return true;
                    }
                    catch (System.ComponentModel.Win32Exception) { }
                    catch (InvalidOperationException) { }
        return false;
    }

    private static void InstallOrRepair(string target)
    {
        string staged = target + ".staging-" + Guid.NewGuid().ToString("N");
        string previous = target + ".previous-" + DateTime.UtcNow.ToString("yyyyMMddHHmmssfff");
        Extract(staged);
        ValidateBundle(staged);
        bool moved = false;
        try
        {
            if (Directory.Exists(target))
            {
                Directory.Move(target, previous);
                moved = true;
            }
            Directory.Move(staged, target);
        }
        catch
        {
            if (moved && !Directory.Exists(target)) Directory.Move(previous, target);
            throw;
        }
        // Retain the prior installation as a rollback copy; never touch user task data.
    }

    private static void MigrateStartup(string root, string target)
    {
        using (RegistryKey key = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run", true))
        {
            if (key == null) return;
            string existing = key.GetValue("Desktop Buddy") as string;
            if (String.IsNullOrEmpty(existing) || existing.IndexOf(root, StringComparison.OrdinalIgnoreCase) < 0 ||
                existing.IndexOf("launch_desktop_buddy.py", StringComparison.OrdinalIgnoreCase) < 0) return;
            string command = "\"" + Path.Combine(target, "runtime", "pythonw.exe") + "\" \"" +
                Path.Combine(target, "launch_desktop_buddy.py") + "\"";
            if (command.Length <= 260) key.SetValue("Desktop Buddy", command, RegistryValueKind.String);
        }
    }

    [STAThread]
    private static int Main(string[] args)
    {
        try
        {
            if (args.Length == 2 && args[0] == "--extract-only")
            {
                Extract(Path.GetFullPath(args[1]));
                return 0;
            }
            if (args.Length == 3 && args[0] == "--shortcut-only")
            {
                CreateShortcut(Path.GetFullPath(args[1]), Path.GetFullPath(args[2]));
                return 0;
            }
            if (args.Length == 2 && args[0] == "--wait-for-pid")
            {
                int pid;
                if (!Int32.TryParse(args[1], out pid) || pid <= 0)
                    throw new ArgumentException("Invalid updater process ID.");
                try
                {
                    using (Process previous = Process.GetProcessById(pid))
                        if (!previous.WaitForExit(30000))
                            throw new IOException("DeskBuddy did not close. Exit the app and run the downloaded installer manually.");
                }
                catch (ArgumentException) { /* Previous process already exited. */ }
            }
            else if (args.Length != 0) throw new ArgumentException("Unknown installer option.");
            Application.EnableVisualStyles();
            string root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "DeskBuddy");
            string target = Path.Combine(root, "DesktopBuddy-__DESKBUDDY_VERSION__");
            using (Mutex mutex = new Mutex(false, @"Local\DeskBuddySetup"))
            {
            bool locked;
            try { locked = mutex.WaitOne(0); } catch (AbandonedMutexException) { locked = true; }
            if (!locked) throw new IOException("Another DeskBuddy installer is already running.");
            try
            {
            string action = Directory.Exists(target) ? "Repair DeskBuddy and refresh the desktop shortcut?" : "Install DeskBuddy and create a desktop shortcut for your Windows account?";
            if (MessageBox.Show(action + "\n\n" + target +
                "\n\nNo administrator permissions are required.", "DeskBuddy Setup",
                MessageBoxButtons.OKCancel, MessageBoxIcon.Information) != DialogResult.OK) return 0;
            if (IsBuddyRunning(root)) throw new IOException("Exit DeskBuddy from the system tray or buddy menu before installing or repairing.");
            InstallOrRepair(target);
            string launcher = Path.Combine(target, "launch_desktop_buddy.py");
            string pythonw = Path.Combine(target, "runtime", "pythonw.exe");
            if (!File.Exists(launcher) || !File.Exists(pythonw))
                throw new IOException("Existing installation is incomplete. Move the installation folder and try again.");
            try
            {
                CreateShortcut(target, Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
                MigrateStartup(root, target);
            }
            catch (Exception error)
            {
                MessageBox.Show("DeskBuddy is installed, but the desktop shortcut could not be created.\n" +
                    error.Message, "DeskBuddy Setup", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
            Process.Start(new ProcessStartInfo(pythonw, "\"" + launcher + "\"") {
                WorkingDirectory = target, UseShellExecute = false
            });
            return 0;
            }
            finally { mutex.ReleaseMutex(); }
            }
        }
        catch (Exception error)
        {
            if (args.Length > 1 && (args[0] == "--extract-only" || args[0] == "--shortcut-only"))
            {
                try { File.WriteAllText(Path.GetFullPath(args[1]) + ".error.txt", error.ToString()); }
                catch { }
                return 1;
            }
            MessageBox.Show(error.Message, "DeskBuddy Setup", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}

using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;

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
            Application.EnableVisualStyles();
            string target = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "DeskBuddy", "DesktopBuddy-1.4");
            if (MessageBox.Show("Install DeskBuddy and create a desktop shortcut for your Windows account?\n\n" + target +
                "\n\nNo administrator permissions are required.", "DeskBuddy Setup",
                MessageBoxButtons.OKCancel, MessageBoxIcon.Information) != DialogResult.OK) return 0;
            if (!Directory.Exists(target)) Extract(target);
            string launcher = Path.Combine(target, "launch_desktop_buddy.py");
            string pythonw = Path.Combine(target, "runtime", "pythonw.exe");
            if (!File.Exists(launcher) || !File.Exists(pythonw))
                throw new IOException("Existing installation is incomplete. Move the installation folder and try again.");
            try
            {
                CreateShortcut(target, Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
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
        catch (Exception error)
        {
            if (args.Length > 0)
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

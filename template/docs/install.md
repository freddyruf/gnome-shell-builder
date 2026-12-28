# Install, go back, remove

`my-shell` stands for the `id` in `project.toml`.

The package adds a session next to Ubuntu's. You choose which one to open each time you log in. Save your work before the first try.

## Install

```bash
sudo apt install ./dist/my-shell_0.1.0_all.deb
```

Then log out, choose your name, press the cog at the bottom right, pick the new session and type your password. Ubuntu remembers the choice.

The first time, the session copies your Ubuntu settings (keyboard, mouse, dock apps, dark style) and adds its own look. After that the two sessions have separate settings. A newer version of the desktop changes only the settings it did not decide before. Documents, apps and passwords are the same in both.

## Go back to Ubuntu

Log out, press the cog, choose **Ubuntu**.

## When something goes wrong

**The session closes and the login screen comes back.** Choose Ubuntu from the cog. After it has closed by itself twice in a row the new session opens with Ubuntu's look and a notification.

**A notification says the desktop is not active.** Ubuntu updated the Shell and this version does not fit it yet. You can keep working. To make it try again:

```bash
rm ~/.local/state/my-shell/starts
```

**The screen stays black.** Press Ctrl+Alt+F3, log in with your name and password, then restart the login screen. This closes the graphical session, so unsaved work is lost:

```bash
sudo systemctl restart gdm
```

To read the errors:

```bash
journalctl --user -b -u org.gnome.Shell@my-shell.service
```

## Remove

Open the Ubuntu session first, then:

```bash
sudo apt remove my-shell
```

Your settings for that session stay. To delete them too:

```bash
rm -rf ~/.config/dconf/my-shell ~/.local/state/my-shell ~/.cache/my-shell
```

While your session is open, `~/.config/gtk-4.0/gtk.css` has one more line, marked `/* my-shell */`. It goes away at logout. If the computer was switched off without a logout it can stay: it has no effect, and you can delete it.

## Login screen (optional)

The package also contains the look of the login screen, **turned off**. It applies to every user of the computer, and a mistake there can keep you from logging in. Turn it on only after the session has worked for a few days, and keep the commands below on another device.

Turn on, visible after a restart:

```bash
sudo update-alternatives --install /usr/share/gnome-shell/gdm-theme.gresource gdm-theme.gresource /usr/share/my-shell/login.gresource 5
```

```bash
sudo update-alternatives --set gdm-theme.gresource /usr/share/my-shell/login.gresource
```

Go back. If the login screen does not work, press Ctrl+Alt+F3 first and log in there:

```bash
sudo update-alternatives --auto gdm-theme.gresource
```

Removing the package goes back too. Before you upgrade to a new Ubuntu version, turn it off: the file is made from the theme installed when the package was built.

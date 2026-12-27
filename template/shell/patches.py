"""Small changes to the code of the installed Shell and of Ubuntu's extensions.

Use them for what CSS cannot reach and shell/js cannot do from outside: a fixed size, a different order, a text.
Each change is (old, new). `old` must appear exactly once in the file, or the build stops: that is how you notice
that an Ubuntu update changed the code. Add a third item, True, when the desktop works without the change."""

SHELL = {
    # 'ui/quickSettings.js': [('const N_COLUMNS = 2;', 'const N_COLUMNS = 3;')],
}

EXTENSIONS = {
    # 'ubuntu-dock@ubuntu.com': {'docking.js': [('old', 'new', True)]},
}

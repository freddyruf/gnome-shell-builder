"""Fake system services on a private bus: network, Bluetooth, battery, users, disks and the rest of what a desktop asks for.

The real system bus is never touched, so every screen can be opened, with the same believable data, on any computer.
    fakes.py LOG READY     LOG gets one JSON line per call received; READY is created when everything answers."""
import json
import os
import pwd
import sys
import warnings
from pathlib import Path

from gi.repository import Gio, GLib

V = GLib.Variant
FD = 'org.freedesktop.'
PROPS = FD + 'DBus.Properties'
PLAIN = bool(os.environ.get('GSB_PLAIN'))  # a computer without battery, Wi-Fi, mobile network and Bluetooth


class Bus:
    def __init__(self, log):
        self.wire, self.log = Gio.bus_get_sync(Gio.BusType.SYSTEM), Path(log)
        self.objects = {}  # (path, interface) -> {property: [signature, value]}

    def own(self, *names):
        for name in names:
            Gio.bus_own_name_on_connection(self.wire, name, Gio.BusNameOwnerFlags.REPLACE, None, None)

    def note(self, *what):
        with self.log.open('a') as f:
            f.write(json.dumps(what, default=str) + '\n')

    def signal(self, path, interface, name, signature, *values):
        self.wire.emit_signal(None, path, interface, name, V(signature, values))

    def change(self, path, interface, **new):
        props = self.objects[path, interface]
        for key, value in new.items():
            props[key][1] = value
        self.signal(path, PROPS, 'PropertiesChanged', '(sa{sv}as)', interface, {k: V(props[k][0], v) for k, v in new.items()}, [])

    def add(self, path, interface, props=None, methods=None):
        """props = {name: (signature, value)}; methods = {name: (signature in, signature out, f)}.
        f returns a tuple of results, or 'error.Name|message'."""
        self.objects[path, interface] = props = {k: list(v) for k, v in (props or {}).items()}
        methods = methods or {}

        def args(signature, way):
            return ''.join(f'<arg type="{t}" direction="{way}"/>' for t in V.split_signature(f'({signature})'))
        xml = f'<node><interface name="{interface}">' + ''.join(
            f'<method name="{n}">{args(i, "in")}{args(o, "out")}</method>' for n, (i, o, _) in methods.items()) + ''.join(
            f'<property name="{n}" type="{s}" access="readwrite"/>' for n, (s, _) in props.items()) + '</interface></node>'
        short = interface.rsplit('.', 1)[-1]

        def called(_c, _s, _p, _i, method, values, reply, *_):
            values = values.unpack()
            self.note(f'{short}.{method}', *values)
            out, f = methods[method][1:]
            result = f(*values) if f else ()
            if isinstance(result, str):
                reply.return_dbus_error(*(result.split('|') if '|' in result else (result, 'fake error')))
            else:
                reply.return_value(V(f'({out})', result or ()) if out else None)

        def written(_c, _s, _p, _i, prop, value):
            self.note(f'{short}.{prop} =', value.unpack())
            self.change(path, interface, **{prop: value.unpack()})
            return True
        self.wire.register_object(path, Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0], called,
                                  lambda _c, _s, _p, _i, prop: V(*props[prop]), written)

    def manager(self, path, under):
        """An ObjectManager that lists every object below `under`."""
        def everything():
            found = {}
            for (where, interface), props in self.objects.items():
                if where.startswith(under) and interface != FD + 'DBus.ObjectManager':
                    found.setdefault(where, {})[interface] = {k: V(*v) for k, v in props.items()}
            return (found,)
        self.add(path, FD + 'DBus.ObjectManager', methods={'GetManagedObjects': ('', 'a{oa{sa{sv}}}', everything)})


def yes(*_):
    return ('yes',)


def session(b):
    """logind, polkit, host name, clock and language."""
    login = FD + 'login1'
    path, seat = '/org/freedesktop/login1', '/org/freedesktop/login1/session/_31'
    uid = os.getuid()
    b.add(path, login + '.Manager', {'BlockInhibited': ('s', ''), 'PreparingForSleep': ('b', False), 'PreparingForShutdown': ('b', False),
                                     'RebootToBootLoaderMenu': ('t', 2**64 - 1), 'ScheduledShutdown': ('(st)', ('', 0)), 'LidClosed': ('b', False)},
          {**{f'Can{n}': ('', 's', yes) for n in ('PowerOff', 'Reboot', 'Suspend', 'Hibernate', 'HybridSleep', 'RebootToBootLoaderMenu',
                                                  'RebootToFirmwareSetup')},
           'GetSession': ('s', 'o', lambda _: (seat,)), 'GetSessionByPID': ('u', 'o', lambda _: (seat,)),
           'ListSessions': ('', 'a(susso)', lambda: ([('1', uid, 'user', 'seat0', seat)],)),
           'ListInhibitors': ('', 'a(ssssuu)', lambda: ([],)), 'Suspend': ('b', '', None), 'PowerOff': ('b', '', None),
           'Reboot': ('b', '', None)})
    b.add(seat, login + '.Session', {'Id': ('s', '1'), 'Active': ('b', True), 'State': ('s', 'active'), 'Type': ('s', 'wayland'),
                                     'Class': ('s', 'user'), 'Remote': ('b', False), 'LockedHint': ('b', False),
                                     'User': ('(uo)', (uid, path + '/user/self')), 'Seat': ('(so)', ('seat0', path + '/seat/seat0'))},
          {'SetLockedHint': ('b', '', None), 'SetBrightness': ('ssu', '', None), 'Activate': ('', '', None)})
    b.own(login)

    # The Shell only offers to lock the screen when a login screen exists.
    b.add('/org/gnome/DisplayManager/Manager', 'org.gnome.DisplayManager.Manager', {'Version': ('s', '50.0')})
    b.own('org.gnome.DisplayManager')

    polkit = '/org/freedesktop/PolicyKit1/Authority'
    b.add(polkit, FD + 'PolicyKit1.Authority', {'BackendName': ('s', 'fake'), 'BackendVersion': ('s', '1'), 'BackendFeatures': ('u', 1)}, {
        'CheckAuthorization': ('(sa{sv})sa{ss}us', '(bba{ss})', lambda *_: ((True, False, {}),)),
        'CancelCheckAuthorization': ('s', '', None), 'EnumerateActions': ('s', 'a(ssssssuuua{ss})', lambda _: ([],)),
        'RegisterAuthenticationAgent': ('(sa{sv})ss', '', None), 'RegisterAuthenticationAgentWithOptions': ('(sa{sv})ssa{sv}', '', None),
        'UnregisterAuthenticationAgent': ('(sa{sv})s', '', None)})
    b.own(FD + 'PolicyKit1')

    b.add('/org/freedesktop/hostname1', FD + 'hostname1', {
        'Hostname': ('s', 'ubuntu'), 'StaticHostname': ('s', 'ubuntu'), 'PrettyHostname': ('s', 'Example laptop'), 'IconName': ('s', 'computer-laptop'),
        'Chassis': ('s', 'laptop'), 'KernelName': ('s', 'Linux'), 'KernelRelease': ('s', '7.0.0-generic'), 'HardwareVendor': ('s', 'Example'),
        'HardwareModel': ('s', 'Laptop 14'), 'FirmwareVersion': ('s', '1.0.0'), 'OperatingSystemPrettyName': ('s', 'Ubuntu 26.04 LTS')},
        {'SetPrettyHostname': ('sb', '', lambda n, _: b.change('/org/freedesktop/hostname1', FD + 'hostname1', PrettyHostname=n)),
         'SetStaticHostname': ('sb', '', None)})
    b.add('/org/freedesktop/timedate1', FD + 'timedate1', {'Timezone': ('s', 'Europe/London'), 'LocalRTC': ('b', False), 'CanNTP': ('b', True),
                                                           'NTP': ('b', True), 'NTPSynchronized': ('b', True)},
          {'SetTime': ('xbb', '', None), 'SetTimezone': ('sb', '', None), 'SetNTP': ('bb', '', None)})
    b.add('/org/freedesktop/locale1', FD + 'locale1', {'Locale': ('as', ['LANG=en_US.UTF-8']), 'X11Layout': ('s', 'us'), 'X11Model': ('s', 'pc105'),
                                                       'X11Variant': ('s', ''), 'X11Options': ('s', ''), 'VConsoleKeymap': ('s', 'us')},
          {'SetLocale': ('asb', '', None), 'SetX11Keyboard': ('ssssbb', '', None)})
    b.own(FD + 'hostname1', FD + 'timedate1', FD + 'locale1')


def users(b):
    base, face = '/org/freedesktop/Accounts', FD + 'Accounts'
    me = pwd.getpwuid(os.getuid())
    paths = {}
    for uid, name, real, kind in ((me.pw_uid, me.pw_name, 'Ada Example', 1), (4242, 'grace', 'Grace Sample', 0)):
        path = paths[uid] = f'{base}/User{uid}'
        b.add(path, face + '.User', {
            'Uid': ('t', uid), 'UserName': ('s', name), 'RealName': ('s', real), 'AccountType': ('i', kind), 'AutomaticLogin': ('b', False),
            'HomeDirectory': ('s', f'/home/{name}'), 'Shell': ('s', '/bin/bash'), 'Email': ('s', ''), 'Locked': ('b', False),
            'LocalAccount': ('b', True), 'LoginFrequency': ('t', 12), 'LoginTime': ('x', 1790000000), 'LoginHistory': ('a(xxa{sv})', []),
            'IconFile': ('s', ''), 'Language': ('s', 'en_US.UTF-8'), 'Languages': ('as', ['en_US.UTF-8']), 'FormatsLocale': ('s', ''),
            'InputSources': ('aa{ss}', []), 'XSession': ('s', ''), 'Session': ('s', 'ubuntu'), 'SessionType': ('s', 'wayland'),
            'PasswordMode': ('i', 0), 'PasswordHint': ('s', ''), 'SystemAccount': ('b', False), 'Saved': ('b', True)},
            {n: (s, '', None) for n, s in (('SetIconFile', 's'), ('SetRealName', 's'), ('SetLanguage', 's'), ('SetPassword', 'ss'),
                                           ('SetAccountType', 'i'), ('SetAutomaticLogin', 'b'), ('SetSession', 's'), ('SetInputSources', 'aa{ss}'))})
        for part, props in (('SessionLimits', {'LimitType': ('u', 0), 'DailySchedule': ('(uu)', (0, 86400)), 'DailyLimit': ('u', 0)}),
                            ('AppFilter', {'AppFilter': ('(bas)', (False, [])), 'AllowUserInstallation': ('b', True), 'AllowSystemInstallation': ('b', True)})):
            b.add(path, 'com.endlessm.ParentalControls.' + part, props)
    b.add(base, face, {'DaemonVersion': ('s', '23.13'), 'HasNoUsers': ('b', False), 'HasMultipleUsers': ('b', True), 'AutomaticLoginUsers': ('ao', [])}, {
        'ListCachedUsers': ('', 'ao', lambda: (list(paths.values()),)),
        'FindUserById': ('x', 'o', lambda i: (paths[i],) if i in paths else f'{face}.Error.Failed|no such user'),
        'FindUserByName': ('s', 'o', lambda n: (paths[me.pw_uid if n == me.pw_name else 4242],)), 'CacheUser': ('s', 'o', lambda _: (paths[me.pw_uid],)),
        'CreateUser': ('ssi', 'o', lambda *_: (paths[4242],)), 'DeleteUser': ('xb', '', None)})
    b.own(face)


def power(b):
    base, face = '/org/freedesktop/UPower', FD + 'UPower'
    battery, mains, mouse = (f'{base}/devices/{n}' for n in ('battery_BAT0', 'line_power_AC', 'mouse_dev'))

    def device(path, kind, level, state, model, supply, icon):
        b.add(path, face + '.Device', {
            'NativePath': ('s', path.rsplit('/', 1)[1]), 'Vendor': ('s', 'Example'), 'Model': ('s', model), 'Serial': ('s', ''), 'UpdateTime': ('t', 1790000000),
            'Type': ('u', kind), 'PowerSupply': ('b', supply), 'HasHistory': ('b', False), 'HasStatistics': ('b', False), 'Online': ('b', False),
            'Energy': ('d', 34.0), 'EnergyEmpty': ('d', 0.0), 'EnergyFull': ('d', 50.0), 'EnergyFullDesign': ('d', 52.0), 'EnergyRate': ('d', 8.2),
            'Voltage': ('d', 11.6), 'ChargeCycles': ('i', 120), 'Luminosity': ('d', 0.0), 'TimeToEmpty': ('x', 14400), 'TimeToFull': ('x', 0),
            'Percentage': ('d', level), 'Temperature': ('d', 30.0), 'IsPresent': ('b', kind != 0), 'State': ('u', state), 'IsRechargeable': ('b', True),
            'Capacity': ('d', 96.0), 'Technology': ('u', 2), 'WarningLevel': ('u', 1), 'BatteryLevel': ('u', 1), 'IconName': ('s', icon),
            'ChargeStartThreshold': ('u', 75), 'ChargeEndThreshold': ('u', 80), 'ChargeThresholdEnabled': ('b', False),
            'ChargeThresholdSupported': ('b', True)}, {'Refresh': ('', '', None), 'EnableChargeThreshold': ('b', '', None)})
    device(battery, 2, 68.0, 2, 'Battery', True, 'battery-level-70-symbolic')
    device(base + '/devices/DisplayDevice', *((0, 0.0, 0) if PLAIN else (2, 68.0, 2)), '', not PLAIN, 'battery-level-70-symbolic')
    device(mains, 1, 0.0, 0, '', True, 'ac-adapter-symbolic')
    device(mouse, 5, 45.0, 2, 'Travel Mouse', False, 'input-mouse-symbolic')
    b.add(base, face, {'DaemonVersion': ('s', '1.91'), 'OnBattery': ('b', not PLAIN), 'LidIsClosed': ('b', False), 'LidIsPresent': ('b', not PLAIN)}, {
        'EnumerateDevices': ('', 'ao', lambda: ([] if PLAIN else [battery, mains, mouse],)), 'GetCriticalAction': ('', 's', lambda: ('PowerOff',)),
        'GetDisplayDevice': ('', 'o', lambda: (base + '/devices/DisplayDevice',))})
    profiles = [{'Profile': V('s', p), 'Driver': V('s', 'fake')} for p in ('power-saver', 'balanced', 'performance')]
    for path, name in ((base + '/PowerProfiles', face + '.PowerProfiles'), ('/net/hadess/PowerProfiles', 'net.hadess.PowerProfiles')):
        b.add(path, name, {'ActiveProfile': ('s', 'balanced'), 'PerformanceInhibited': ('s', ''), 'PerformanceDegraded': ('s', ''),
                           'Profiles': ('aa{sv}', profiles), 'Actions': ('as', []), 'ActiveProfileHolds': ('aa{sv}', []), 'Version': ('s', '0.30')},
              {'HoldProfile': ('sss', 'u', lambda *_: (1,)), 'ReleaseProfile': ('u', '', None)})
        b.own(name)
    b.own(face)


def network(b):
    base, face = '/org/freedesktop/NetworkManager', FD + 'NetworkManager'
    wired, wifi, modem = (f'{base}/Devices/{n}' for n in (1, 2, 3))
    settings, active = {}, []

    def connection(number, kind, name, **parts):
        path = f'{base}/Settings/{number}'
        data = {'connection': {'id': V('s', name), 'uuid': V('s', f'1111111{number}-2222-3333-4444-555555555555'), 'type': V('s', kind),
                               'timestamp': V('t', 1790000000)}, **parts}
        settings[path] = data
        b.add(path, face + '.Settings.Connection', {'Unsaved': ('b', False), 'Flags': ('u', 0), 'Filename': ('s', '')}, {
            'GetSettings': ('', 'a{sa{sv}}', lambda: (data,)), 'GetSecrets': ('s', 'a{sa{sv}}', lambda _: ({},)),
            'Update2': ('a{sa{sv}}ua{sv}', 'a{sv}', lambda *_: ({},)), 'Update': ('a{sa{sv}}', '', None), 'Delete': ('', '', None)})
        return path

    def ssid(name):
        return V('ay', name.encode())
    ethernet = connection(1, '802-3-ethernet', 'Wired connection 1', **{'802-3-ethernet': {}, 'ipv4': {'method': V('s', 'auto')}, 'ipv6': {'method': V('s', 'auto')}})
    home = connection(2, '802-11-wireless', 'Home', **{'802-11-wireless': {'ssid': ssid('Home'), 'mode': V('s', 'infrastructure')},
                      '802-11-wireless-security': {'key-mgmt': V('s', 'wpa-psk')}, 'ipv4': {'method': V('s', 'auto')}, 'ipv6': {'method': V('s', 'auto')}})
    vpn = connection(3, 'vpn', 'Office', vpn={'service-type': V('s', FD + 'NetworkManager.openvpn')})
    mobile = connection(4, 'gsm', 'Example Mobile', gsm={'apn': V('s', 'internet.example')})

    points = []
    for n, (name, strength, open_) in enumerate((('Home', 82, False), ('Coffee Corner', 64, True), ('Library', 51, False), ('Neighbour 5G', 37, False),
                                                 ('Guest', 22, True))):
        path = f'{base}/AccessPoint/{n + 1}'
        points.append(path)
        b.add(path, face + '.AccessPoint', {
            'Flags': ('u', 0 if open_ else 1), 'WpaFlags': ('u', 0), 'RsnFlags': ('u', 0 if open_ else 0x188), 'Ssid': ('ay', name.encode()),
            'Frequency': ('u', 5180), 'HwAddress': ('s', f'02:00:00:00:00:0{n}'), 'Mode': ('u', 2), 'MaxBitrate': ('u', 540000),
            'Bandwidth': ('u', 80), 'Strength': ('y', strength), 'LastSeen': ('i', 100)})

    def address(kind, ip, mask, gateway):
        path = f'{base}/{kind}Config/1'
        v4 = kind == 'IP4'
        b.add(path, f'{face}.{kind}Config', {
            'AddressData': ('aa{sv}', [{'address': V('s', ip), 'prefix': V('u', mask)}]), 'Gateway': ('s', gateway),
            'Addresses': ('aau' if v4 else 'a(ayuay)', []), 'Routes': ('aau' if v4 else 'a(ayuayu)', []), 'RouteData': ('aa{sv}', []),
            'Domains': ('as', []), 'Searches': ('as', []), 'DnsOptions': ('as', []), 'DnsPriority': ('i', 100),
            **({'NameserverData': ('aa{sv}', [{'address': V('s', '192.0.2.1')}]), 'Nameservers': ('au', []), 'WinsServers': ('au', []),
                'WinsServerData': ('as', [])} if v4 else {'Nameservers': ('aay', [])})})
        return path
    four, six = address('IP4', '192.0.2.24', 24, '192.0.2.1'), address('IP6', '2001:db8::24', 64, '2001:db8::1')

    def activate(number, conn, device, kind, name, special='/'):
        path = f'{base}/ActiveConnection/{number}'
        active.append(path)
        b.add(path, face + '.Connection.Active', {
            'Connection': ('o', conn), 'SpecificObject': ('o', special), 'Id': ('s', name), 'Uuid': ('s', settings[conn]['connection']['uuid'].get_string()),
            'Type': ('s', kind), 'Devices': ('ao', [device]), 'State': ('u', 2), 'StateFlags': ('u', 0xc), 'Default': ('b', number == 1),
            'Ip4Config': ('o', four), 'Dhcp4Config': ('o', '/'), 'Default6': ('b', number == 1), 'Ip6Config': ('o', six), 'Dhcp6Config': ('o', '/'),
            'Vpn': ('b', False), 'Controller': ('o', '/'), 'Master': ('o', '/')})
        return path
    on_wired = activate(1, ethernet, wired, '802-3-ethernet', 'Wired connection 1')
    on_wifi = activate(2, home, wifi, '802-11-wireless', 'Home', points[0])

    def device(path, name, kind, state, connection_, available, **extra):
        b.add(path, face + '.Device', {
            'Udi': ('s', '/sys/' + name), 'Path': ('s', name), 'Interface': ('s', name), 'IpInterface': ('s', name), 'Driver': ('s', 'fake'),
            'DriverVersion': ('s', '1'), 'FirmwareVersion': ('s', ''), 'Capabilities': ('u', 3), 'Ip4Address': ('u', 0), 'State': ('u', state),
            'StateReason': ('(uu)', (state, 0)), 'ActiveConnection': ('o', connection_), 'Ip4Config': ('o', four if state == 100 else '/'),
            'Dhcp4Config': ('o', '/'), 'Ip6Config': ('o', six if state == 100 else '/'), 'Dhcp6Config': ('o', '/'), 'Managed': ('b', True),
            'Autoconnect': ('b', True), 'FirmwareMissing': ('b', False), 'NmPluginMissing': ('b', False), 'DeviceType': ('u', kind),
            'AvailableConnections': ('ao', available), 'PhysicalPortId': ('s', ''), 'Mtu': ('u', 1500), 'Metered': ('u', 4),
            'LldpNeighbors': ('aa{sv}', []), 'Real': ('b', True), 'Ip4Connectivity': ('u', 4), 'Ip6Connectivity': ('u', 4),
            'InterfaceFlags': ('u', 0x10003), 'HwAddress': ('s', '02:00:00:00:01:00'), 'Ports': ('ao', []), **extra},
            {'Disconnect': ('', '', None), 'Reapply': ('a{sa{sv}}tu', '', None)})
    device(wired, 'enp1s0', 1, 100, on_wired, [ethernet])
    b.add(wired, face + '.Device.Wired', {'HwAddress': ('s', '02:00:00:00:01:00'), 'PermHwAddress': ('s', '02:00:00:00:01:00'), 'Speed': ('u', 1000),
                                          'S390Subchannels': ('as', []), 'Carrier': ('b', True)})
    device(wifi, 'wlp2s0', 2, 100, on_wifi, [home])
    b.add(wifi, face + '.Device.Wireless', {
        'HwAddress': ('s', '02:00:00:00:02:00'), 'PermHwAddress': ('s', '02:00:00:00:02:00'), 'Mode': ('u', 2), 'Bitrate': ('u', 540000),
        'AccessPoints': ('ao', points), 'ActiveAccessPoint': ('o', points[0]), 'WirelessCapabilities': ('u', 0xfff), 'LastScan': ('x', 1000)},
        {'RequestScan': ('a{sv}', '', None), 'GetAllAccessPoints': ('', 'ao', lambda: (points,)), 'GetAccessPoints': ('', 'ao', lambda: (points,))})
    device(modem, 'cdc-wdm0', 8, 30, '/', [mobile], Udi=('s', '/org/freedesktop/ModemManager1/Modem/0'))
    b.add(modem, face + '.Device.Modem', {'ModemCapabilities': ('u', 8), 'CurrentCapabilities': ('u', 8), 'DeviceId': ('s', ''), 'OperatorCode': ('s', ''), 'Apn': ('s', '')})

    everything = [wired] if PLAIN else [wired, wifi, modem]
    b.add(base, face, {
        'Devices': ('ao', everything), 'AllDevices': ('ao', everything), 'Checkpoints': ('ao', []), 'NetworkingEnabled': ('b', True),
        'WirelessEnabled': ('b', True), 'WirelessHardwareEnabled': ('b', True), 'WwanEnabled': ('b', True), 'WwanHardwareEnabled': ('b', True),
        'WimaxEnabled': ('b', False), 'WimaxHardwareEnabled': ('b', False), 'RadioFlags': ('u', 3), 'ActiveConnections': ('ao', [on_wired] if PLAIN else active),
        'PrimaryConnection': ('o', on_wired), 'PrimaryConnectionType': ('s', '802-3-ethernet'), 'Metered': ('u', 4), 'ActivatingConnection': ('o', '/'),
        'Startup': ('b', False), 'Version': ('s', '1.56.0'), 'VersionInfo': ('au', [0x13800]), 'Capabilities': ('au', []), 'State': ('u', 70),
        'Connectivity': ('u', 4), 'ConnectivityCheckAvailable': ('b', True), 'ConnectivityCheckEnabled': ('b', True),
        'ConnectivityCheckUri': ('s', ''), 'GlobalDnsConfiguration': ('a{sv}', {})}, {
        'ActivateConnection': ('ooo', 'o', lambda *_: (on_wifi,)), 'AddAndActivateConnection2': ('a{sa{sv}}ooa{sv}', 'ooa{sv}', lambda *_: (home, on_wifi, {})),
        'DeactivateConnection': ('o', '', None), 'GetPermissions': ('', 'a{ss}', lambda: ({f'{face}.{p}': 'yes' for p in (
            'network-control', 'wifi.share.protected', 'wifi.share.open', 'settings.modify.system', 'settings.modify.own', 'enable-disable-wifi',
            'enable-disable-network', 'enable-disable-wwan', 'wifi.scan')},)),
        'CheckConnectivity': ('', 'u', lambda: (4,)), 'GetDevices': ('', 'ao', lambda: (everything,)), 'state': ('', 'u', lambda: (70,))})
    b.add(base + '/Settings', face + '.Settings', {'Connections': ('ao', [ethernet, home, vpn, mobile]), 'Hostname': ('s', 'ubuntu'), 'CanModify': ('b', True),
                                                   'VersionId': ('t', 1)}, {
        'ListConnections': ('', 'ao', lambda: ([ethernet, home, vpn, mobile],)), 'AddConnection': ('a{sa{sv}}', 'o', lambda _: (home,)),
        'AddConnection2': ('a{sa{sv}}ua{sv}', 'oa{sv}', lambda *_: (home, {}))})
    b.add(base + '/AgentManager', face + '.AgentManager', methods={'Register': ('s', '', None), 'RegisterWithCapabilities': ('su', '', None), 'Unregister': ('', '', None)})
    b.manager('/org/freedesktop', base)
    b.own(face)


def mobile_broadband(b):
    face = FD + 'ModemManager1'
    base = '/org/freedesktop/ModemManager1'
    modem, sim = base + '/Modem/0', base + '/SIM/0'
    b.add(modem, face + '.Modem', {
        'Manufacturer': ('s', 'Example'), 'Model': ('s', 'WWAN LTE'), 'Revision': ('s', '21.3.8'), 'EquipmentIdentifier': ('s', '350000000000000'),
        'State': ('i', 8), 'StateFailedReason': ('u', 0), 'UnlockRequired': ('u', 1), 'UnlockRetries': ('a{uu}', {2: 3, 4: 10}),
        'SignalQuality': ('(ub)', (62, True)), 'AccessTechnologies': ('u', 1 << 14), 'CurrentModes': ('(uu)', (14, 8)),
        'SupportedModes': ('a(uu)', [(14, 8), (8, 0), (6, 4), (2, 0)]), 'Sim': ('o', sim), 'SimSlots': ('ao', [sim]), 'PrimarySimSlot': ('u', 1), 'OwnNumbers': ('as', []), 'Ports': ('a(su)', []),
        'PrimaryPort': ('s', 'cdc-wdm0'), 'Device': ('s', '/sys/fake'), 'Drivers': ('as', ['fake']), 'CurrentCapabilities': ('u', 8)})
    b.add(modem, face + '.Modem.Modem3gpp', {'OperatorName': ('s', 'Example Mobile'), 'OperatorCode': ('s', '00101'), 'RegistrationState': ('u', 1),
                                             'EnabledFacilityLocks': ('u', 1), 'Imei': ('s', '350000000000000')})
    b.add(sim, face + '.Sim', {'Active': ('b', True), 'SimIdentifier': ('s', '1'), 'Imsi': ('s', ''), 'OperatorName': ('s', 'Example Mobile'), 'OperatorIdentifier': ('s', '00101')})
    b.manager(base, base + '/')
    b.own(face)


def bluetooth(b):
    root, A, D = '/org/bluez/hci0', 'org.bluez.Adapter1', 'org.bluez.Device1'
    b.add('/org/bluez', 'org.bluez.AgentManager1', methods={'RegisterAgent': ('os', '', None), 'RequestDefaultAgent': ('o', '', None), 'UnregisterAgent': ('o', '', None)})
    b.add(root, A, {
        'Address': ('s', '02:11:22:33:44:55'), 'AddressType': ('s', 'public'), 'Name': ('s', 'ubuntu'), 'Alias': ('s', 'Example laptop'), 'Class': ('u', 0x10c),
        'Powered': ('b', True), 'PowerState': ('s', 'on'), 'Discoverable': ('b', False), 'DiscoverableTimeout': ('u', 0), 'Pairable': ('b', True),
        'Discovering': ('b', False)}, {
        'StartDiscovery': ('', '', lambda: b.change(root, A, Discovering=True)), 'StopDiscovery': ('', '', lambda: b.change(root, A, Discovering=False)),
        'SetDiscoveryFilter': ('a{sv}', '', None), 'RemoveDevice': ('o', '', None)})
    for name, mac, icon, kind, known, on in (('Studio Headphones', '02:00:00:00:00:01', 'audio-headset', 0x240404, True, True),
                                             ('Travel Mouse', '02:00:00:00:00:02', 'input-mouse', 0x580, True, False),
                                             ('Phone', '02:00:00:00:00:03', 'phone', 0x20c, False, False)):
        path = f'{root}/dev_{mac.replace(":", "_")}'

        def link(state, path=path):
            return lambda *_: b.change(path, D, Connected=state)
        b.add(path, D, {
            'Address': ('s', mac), 'AddressType': ('s', 'public'), 'Name': ('s', name), 'Alias': ('s', name), 'Icon': ('s', icon), 'Class': ('u', kind),
            'Appearance': ('q', 0), 'Paired': ('b', known), 'Bonded': ('b', known), 'Trusted': ('b', known), 'Blocked': ('b', False), 'Connected': ('b', on),
            'LegacyPairing': ('b', False), 'Adapter': ('o', root), 'UUIDs': ('as', ['0000110b-0000-1000-8000-00805f9b34fb']), 'ServicesResolved': ('b', on)}, {
            'Connect': ('', '', link(True)), 'Disconnect': ('', '', link(False)), 'Pair': ('', '', link(True)), 'CancelPairing': ('', '', None)})
    b.manager('/', '/org/bluez')
    b.own('org.bluez')
    b.add('/com/ubuntu/USBCreator', 'com.ubuntu.USBCreator', {}, {'KVMOk': ('', 'b', lambda: (False,)), 'Shutdown': ('', '', None)})
    b.own('com.ubuntu.USBCreator')


def disks(b):
    face, base = FD + 'UDisks2', '/org/freedesktop/UDisks2'
    b.add(base + '/Manager', face + '.Manager', {'Version': ('s', '2.10.91'), 'SupportedFilesystems': ('as', ['ext4', 'vfat', 'btrfs', 'xfs', 'ntfs']),
                                                 'SupportedEncryptionTypes': ('as', ['luks1', 'luks2']), 'DefaultEncryptionType': ('s', 'luks2')}, {
        'GetBlockDevices': ('a{sv}', 'ao', lambda _: ([p for p, f in b.objects if f == face + '.Block'],)),
        'CanFormat': ('s', '(bs)', lambda _: ((True, ''),)), 'CanResize': ('s', '(bts)', lambda _: ((True, 7, ''),)), 'CanCheck': ('s', '(bs)', lambda _: ((True, ''),)),
        'CanRepair': ('s', '(bs)', lambda _: ((True, ''),)), 'ResolveDevice': ('a{sv}a{sv}', 'ao', lambda *_: ([],))})

    def raw(path):
        return path.encode() + b'\0'

    def drive(name, model, size, removable, media=''):
        path = f'{base}/drives/{name}'
        b.add(path, face + '.Drive', {
            'Vendor': ('s', 'Example'), 'Model': ('s', model), 'Revision': ('s', '1.0'), 'Serial': ('s', 'EX0001'), 'WWN': ('s', ''), 'Id': ('s', name),
            'Configuration': ('a{sv}', {}), 'Media': ('s', media), 'MediaCompatibility': ('as', []), 'MediaRemovable': ('b', removable), 'MediaAvailable': ('b', True),
            'MediaChangeDetected': ('b', True), 'Size': ('t', size), 'TimeDetected': ('t', 1), 'TimeMediaDetected': ('t', 1), 'Optical': ('b', False),
            'OpticalBlank': ('b', False), 'OpticalNumTracks': ('u', 0), 'OpticalNumAudioTracks': ('u', 0), 'OpticalNumDataTracks': ('u', 0),
            'OpticalNumSessions': ('u', 0), 'RotationRate': ('i', 0), 'ConnectionBus': ('s', 'usb' if removable else ''), 'Seat': ('s', 'seat0'),
            'Removable': ('b', removable), 'Ejectable': ('b', removable), 'SortKey': ('s', name), 'CanPowerOff': ('b', removable), 'SiblingId': ('s', '')},
            {'Eject': ('a{sv}', '', None), 'PowerOff': ('a{sv}', '', None), 'SetConfiguration': ('a{sv}a{sv}', '', None)})
        return path

    def block(name, drive_, size, kind='', usage='', label='', hint_system=True, table=None, part=None, mounts=None):
        path = f'{base}/block_devices/{name}'
        b.add(path, face + '.Block', {
            'Device': ('ay', raw(f'/dev/{name}')), 'PreferredDevice': ('ay', raw(f'/dev/{name}')), 'Symlinks': ('aay', []), 'DeviceNumber': ('t', 1), 'Id': ('s', name),
            'Size': ('t', size), 'ReadOnly': ('b', False), 'Drive': ('o', drive_), 'MDRaid': ('o', '/'), 'MDRaidMember': ('o', '/'), 'IdUsage': ('s', usage),
            'IdType': ('s', kind), 'IdVersion': ('s', '1.0'), 'IdLabel': ('s', label), 'IdUUID': ('s', f'0000-{name}'), 'Configuration': ('a(sa{sv})', []),
            'CryptoBackingDevice': ('o', '/'), 'HintPartitionable': ('b', True), 'HintSystem': ('b', hint_system), 'HintIgnore': ('b', False), 'HintAuto': ('b', not hint_system),
            'HintName': ('s', ''), 'HintIconName': ('s', ''), 'HintSymbolicIconName': ('s', ''), 'UserspaceMountOptions': ('as', [])},
            {'Format': ('sa{sv}', '', None), 'Rescan': ('a{sv}', '', None), 'GetSecretConfiguration': ('a{sv}', 'a(sa{sv})', lambda _: ([],))})
        if table:
            b.add(path, face + '.PartitionTable', {'Partitions': ('ao', [f'{base}/block_devices/{p}' for p in table]), 'Type': ('s', 'gpt')},
                  {'CreatePartition': ('ttssa{sv}', 'o', lambda *_: (path,))})
        if part:
            b.add(path, face + '.Partition', {'Number': ('u', part[0]), 'Type': ('s', part[2]), 'Flags': ('t', 0), 'Offset': ('t', part[1]), 'Size': ('t', size),
                                              'Name': ('s', part[3]), 'UUID': ('s', f'part-{name}'), 'Table': ('o', f'{base}/block_devices/{part[4]}'),
                                              'IsContainer': ('b', False), 'IsContained': ('b', False)}, {'Delete': ('a{sv}', '', None), 'Resize': ('ta{sv}', '', None)})
        if mounts is not None:
            b.add(path, face + '.Filesystem', {'MountPoints': ('aay', [raw(m) for m in mounts]), 'Size': ('t', size)},
                  {'Mount': ('a{sv}', 's', lambda _: ('/media/user/' + (label or name),)), 'Unmount': ('a{sv}', '', None), 'SetLabel': ('sa{sv}', '', None)})
    G = 10**9
    ssd, stick = drive('Example_SSD', 'NVMe SSD 512GB', 512 * G, False), drive('Example_USB', 'USB Stick', 32 * G, True, 'thumb')
    linux, efi = '0fc63daf-8483-4772-8e79-3d69d8477de4', 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b'
    block('nvme0n1', ssd, 512 * G, table=['nvme0n1p1', 'nvme0n1p2', 'nvme0n1p3'])
    block('nvme0n1p1', ssd, G, 'vfat', 'filesystem', 'EFI', part=(1, 1 << 20, efi, 'EFI System Partition', 'nvme0n1'), mounts=['/boot/efi'])
    block('nvme0n1p2', ssd, 200 * G, 'ext4', 'filesystem', 'Ubuntu', part=(2, G, linux, '', 'nvme0n1'), mounts=['/'])
    block('nvme0n1p3', ssd, 260 * G, 'ext4', 'filesystem', 'Data', part=(3, 201 * G, linux, '', 'nvme0n1'), mounts=[])
    block('sda', stick, 32 * G, hint_system=False, table=['sda1'])
    block('sda1', stick, 32 * G - (1 << 20), 'vfat', 'filesystem', 'BACKUP', hint_system=False, part=(1, 1 << 20, 'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7', '', 'sda'), mounts=[])
    b.manager(base, base + '/')
    b.own(face)


def security_and_peripherals(b):
    """Firmware, Thunderbolt, fingerprints, printers, remote login, colour."""
    def attribute(ident, name, flags, result, level):
        return {'AppstreamId': V('s', ident), 'Name': V('s', name), 'Flags': V('t', flags), 'HsiResult': V('u', result), 'HsiLevel': V('u', level),
                'Summary': V('s', name), 'Description': V('s', f'What {name} protects.'), 'HsiResultSuccess': V('u', 1), 'Uri': V('s', '')}
    b.add('/', FD + 'fwupd', {'HostSecurityId': ('s', 'HSI:1 (v2.1.6)'), 'DaemonVersion': ('s', '2.1.6'), 'HostProduct': ('s', 'Laptop 14'), 'Tainted': ('b', False),
                              'Interactive': ('b', False), 'Status': ('u', 1), 'Percentage': ('u', 0)}, {
        'GetHostSecurityAttrs': ('', 'aa{sv}', lambda: ([attribute('org.fwupd.hsi.Uefi.SecureBoot', 'UEFI Secure Boot', 1, 1, 1),
                                                         attribute('org.fwupd.hsi.Tpm.Version20', 'TPM v2.0', 1, 1, 1),
                                                         attribute('org.fwupd.hsi.Kernel.Lockdown', 'Linux Kernel Lockdown', 0, 2, 0)],)),
        'GetHostSecurityEvents': ('u', 'aa{sv}', lambda _: ([],)), 'GetDevices': ('', 'aa{sv}', lambda: ([],)), 'SetFeatureFlags': ('t', '', None)})
    b.own(FD + 'fwupd')

    bolt = '/org/freedesktop/bolt'
    dock = bolt + '/devices/dock'
    b.add(bolt, FD + 'bolt1.Manager', {'Version': ('u', 1), 'AuthMode': ('s', 'enabled'), 'SecurityLevel': ('s', 'user'), 'Probing': ('b', False), 'DefaultPolicy': ('s', 'auto'),
                                       'Generation': ('u', 4), 'PowerState': ('s', 'on')}, {
        'ListDomains': ('', 'ao', lambda: ([bolt + '/domains/0'],)), 'ListDevices': ('', 'ao', lambda: ([dock],)), 'EnrollDevice': ('sss', 'o', lambda *_: (dock,)),
        'ForgetDevice': ('s', '', None)})
    b.add(dock, FD + 'bolt1.Device', {'Uid': ('s', 'aa'), 'Name': ('s', 'Desk Dock'), 'Vendor': ('s', 'Example'), 'Label': ('s', ''), 'Type': ('s', 'peripheral'),
                                      'Generation': ('u', 4), 'Status': ('s', 'authorized'), 'AuthFlags': ('s', 'none'), 'Parent': ('s', ''), 'SysfsPath': ('s', ''),
                                      'Stored': ('b', True), 'Policy': ('s', 'auto'), 'Key': ('s', 'missing'), 'Domain': ('o', bolt + '/domains/0'),
                                      'StoreTime': ('t', 1790000000), 'AuthorizeTime': ('t', 1790000000), 'ConnectTime': ('t', 1790000000), 'LinkSpeed': ('(uuuu)', (20, 20, 2, 2))},
          {'Authorize': ('s', '', None)})
    b.own(FD + 'bolt')

    finger, reader = 'net.reactivated.Fprint', '/net/reactivated/Fprint/Device/0'
    b.add('/net/reactivated/Fprint/Manager', finger + '.Manager', methods={'GetDefaultDevice': ('', 'o', lambda: (reader,)), 'GetDevices': ('', 'ao', lambda: ([reader],))})
    b.add(reader, finger + '.Device', {'name': ('s', 'Fingerprint reader'), 'num-enroll-stages': ('i', 3), 'scan-type': ('s', 'press'), 'finger-present': ('b', False),
                                       'finger-needed': ('b', False)}, {
        'ListEnrolledFingers': ('s', 'as', lambda _: finger + '.Error.NoEnrolledPrints'), 'Claim': ('s', '', None), 'Release': ('', '', None),
        'EnrollStart': ('s', '', None), 'EnrollStop': ('', '', None), 'DeleteEnrolledFingers2': ('', '', None), 'VerifyStart': ('s', '', None), 'VerifyStop': ('', '', None)})
    b.own(finger)

    b.add('/', 'org.opensuse.CupsPkHelper.Mechanism', methods={'DevicesGet': ('iiasas', 'sa{ss}', lambda *_: ('', {
        'device-uri:0': 'dnssd://Office._ipp._tcp.local/', 'device-info:0': 'Office Laser', 'device-class:0': 'network', 'device-make-and-model:0': 'Example Laser 1'}))})
    b.own('org.opensuse.CupsPkHelper.Mechanism')


def radio(b):
    """Airplane mode lives on the session bus, where the settings daemon would put it."""
    face = 'org.gnome.SettingsDaemon.Rfkill'
    b.add('/org/gnome/SettingsDaemon/Rfkill', face, {n: ('b', v) for n, v in (
        ('AirplaneMode', False), ('HardwareAirplaneMode', False), ('HasAirplaneMode', not PLAIN), ('ShouldShowAirplaneMode', not PLAIN), ('BluetoothAirplaneMode', False),
        ('BluetoothHardwareAirplaneMode', False), ('BluetoothHasAirplaneMode', not PLAIN), ('WwanAirplaneMode', False), ('WwanHardwareAirplaneMode', False),
        ('WwanHasAirplaneMode', not PLAIN))})
    b.add('/org/gnome/SettingsDaemon/Color', 'org.gnome.SettingsDaemon.Color', {
        'NightLightActive': ('b', False), 'DisabledUntilTomorrow': ('b', False), 'Temperature': ('u', 6500), 'Sunrise': ('d', 7.0), 'Sunset': ('d', 19.0)},
        {'NightLightPreview': ('u', '', None)})
    b.own(face, 'org.gnome.SettingsDaemon.Color')


def main(log, ready):
    warnings.simplefilter('ignore', DeprecationWarning)  # register_object is the only way from Python
    system = Bus(log)
    for service in (session, users, power, network, *(() if PLAIN else (mobile_broadband, bluetooth)), disks, security_and_peripherals):
        service(system)
    own = Bus(log)
    own.wire = Gio.bus_get_sync(Gio.BusType.SESSION)
    radio(own)
    for bus in (system, own):
        bus.wire.flush_sync()
    GLib.timeout_add(100, lambda: Path(ready).touch())
    GLib.MainLoop().run()


if __name__ == '__main__':
    main(*sys.argv[1:])

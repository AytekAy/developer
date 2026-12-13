-- Demo inventory seed for NetScope
INSERT INTO devices (name, host, community, vendor, sys_name, sys_descr, status, last_seen, source)
VALUES
  ('3Com-Core-5500G', '10.20.0.1', 'public', '3Com', '3Com-Core-5500G', 'Demo network device', 'online', CURRENT_TIMESTAMP, 'demo'),
  ('TP-Link-T1600G-52PS', '10.20.0.24', 'public', 'TP-Link', 'TP-Link-T1600G-52PS', 'Demo network device', 'online', CURRENT_TIMESTAMP, 'demo'),
  ('Ruckus-WLAN-02', '10.20.0.42', 'public', 'Ruckus', 'Ruckus-WLAN-02', 'Demo network device', 'offline', CURRENT_TIMESTAMP, 'demo'),
  ('Xerox-WorkCentre-6515', '10.20.0.63', 'public', 'Xerox', 'Xerox-WorkCentre-6515', 'Demo network device', 'online', CURRENT_TIMESTAMP, 'demo');

INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '1', 'Port 1', 'GE interface 1', 1000000000, '1', '1', 125700000, 98420000
FROM devices WHERE name = '3Com-Core-5500G' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '2', 'Port 2', 'GE interface 2', 1000000000, '1', '1', 126400000, 98840000
FROM devices WHERE name = '3Com-Core-5500G' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '3', 'Port 3', 'GE interface 3', 1000000000, '1', '1', 127100000, 99260000
FROM devices WHERE name = '3Com-Core-5500G' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '4', 'Port 4', 'GE interface 4', 1000000000, '1', '1', 127800000, 99680000
FROM devices WHERE name = '3Com-Core-5500G' AND source = 'demo';

INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '1', 'Port 1', 'GE interface 1', 1000000000, '1', '1', 125700000, 98420000
FROM devices WHERE name = 'TP-Link-T1600G-52PS' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '2', 'Port 2', 'GE interface 2', 1000000000, '1', '1', 126400000, 98840000
FROM devices WHERE name = 'TP-Link-T1600G-52PS' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '3', 'Port 3', 'GE interface 3', 1000000000, '1', '1', 127100000, 99260000
FROM devices WHERE name = 'TP-Link-T1600G-52PS' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '4', 'Port 4', 'GE interface 4', 1000000000, '1', '1', 127800000, 99680000
FROM devices WHERE name = 'TP-Link-T1600G-52PS' AND source = 'demo';

INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '1', 'Port 1', 'GE interface 1', 1000000000, '1', '1', 125700000, 98420000
FROM devices WHERE name = 'Ruckus-WLAN-02' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '2', 'Port 2', 'GE interface 2', 1000000000, '1', '1', 126400000, 98840000
FROM devices WHERE name = 'Ruckus-WLAN-02' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '3', 'Port 3', 'GE interface 3', 1000000000, '1', '1', 127100000, 99260000
FROM devices WHERE name = 'Ruckus-WLAN-02' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '4', 'Port 4', 'GE interface 4', 1000000000, '1', '1', 127800000, 99680000
FROM devices WHERE name = 'Ruckus-WLAN-02' AND source = 'demo';

INSERT INTO metrics (interface_id, in_octets, out_octets)
SELECT id, in_octets, out_octets FROM interfaces
WHERE device_id IN (SELECT id FROM devices WHERE source = 'demo');

INSERT INTO links (source_device_id, source_port, target_device_id, target_port, protocol)
SELECT core.id, 'Port 24', dell.id, 'Port 2', 'LLDP'
FROM devices core, devices dell
WHERE core.name = '3Com-Core-5500G' AND core.source = 'demo'
  AND dell.name = 'TP-Link-T1600G-52PS' AND dell.source = 'demo';

INSERT INTO links (source_device_id, source_port, target_device_id, target_port, protocol)
SELECT dell.id, 'Port 12', ruckus.id, 'Port 1', 'LLDP'
FROM devices dell, devices ruckus
WHERE dell.name = 'TP-Link-T1600G-52PS' AND dell.source = 'demo'
  AND ruckus.name = 'Ruckus-WLAN-02' AND ruckus.source = 'demo';

INSERT INTO network_hosts (ip_address, mac_address, hostname, alive, scan_source)
VALUES
  ('10.20.7.21', '3c:52:82:8a:11:01', 'Demo-PC-01', 1, 'demo'),
  ('10.20.7.22', '4a:71:9d:22:44:02', 'Demo-PC-02', 1, 'demo'),
  ('10.20.7.23', '00:16:35:bb:63:03', 'Demo-PC-03', 1, 'demo'),
  ('10.20.7.63', '78:ac:c0:44:aa:04', 'Xerox-WorkCentre-6515', 1, 'demo');

INSERT INTO arp_entries (ip_address, mac_address, interface_name, hostname, arp_type)
VALUES
  ('10.20.7.21', '3c:52:82:8a:11:01', 'Port 1', 'Demo-PC-01', 'dynamic'),
  ('10.20.7.22', '4a:71:9d:22:44:02', 'Port 2', 'Demo-PC-02', 'dynamic'),
  ('10.20.7.23', '00:16:35:bb:63:03', 'Port 3', 'Demo-PC-03', 'dynamic'),
  ('10.20.7.63', '78:ac:c0:44:aa:04', 'Port 4', 'Xerox-WorkCentre-6515', 'dynamic');

INSERT INTO port_mappings (device_id, interface_id, mac_address, ip_address, hostname, vlan_id)
SELECT core.id, iface.id, '3c:52:82:8a:11:01', '10.20.7.21', 'Demo-PC-01', 10
FROM devices core JOIN interfaces iface ON iface.device_id = core.id
WHERE core.name = '3Com-Core-5500G' AND core.source = 'demo' AND iface.name = 'Port 1';
INSERT INTO port_mappings (device_id, interface_id, mac_address, ip_address, hostname, vlan_id)
SELECT core.id, iface.id, '4a:71:9d:22:44:02', '10.20.7.22', 'Demo-PC-02', 20
FROM devices core JOIN interfaces iface ON iface.device_id = core.id
WHERE core.name = '3Com-Core-5500G' AND core.source = 'demo' AND iface.name = 'Port 2';
INSERT INTO port_mappings (device_id, interface_id, mac_address, ip_address, hostname, vlan_id)
SELECT core.id, iface.id, '00:16:35:bb:63:03', '10.20.7.23', 'Demo-PC-03', 10
FROM devices core JOIN interfaces iface ON iface.device_id = core.id
WHERE core.name = '3Com-Core-5500G' AND core.source = 'demo' AND iface.name = 'Port 3';
INSERT INTO port_mappings (device_id, interface_id, mac_address, ip_address, hostname, vlan_id)
SELECT core.id, iface.id, '78:ac:c0:44:aa:04', '10.20.7.63', 'Xerox-WorkCentre-6515', 20
FROM devices core JOIN interfaces iface ON iface.device_id = core.id
WHERE core.name = '3Com-Core-5500G' AND core.source = 'demo' AND iface.name = 'Port 4';

INSERT INTO open_ports (host_id, port, protocol, service)
SELECT id, 22, 'tcp', 'ssh' FROM network_hosts WHERE scan_source = 'demo';
INSERT INTO open_ports (host_id, port, protocol, service)
SELECT id, 445, 'tcp', 'microsoft-ds' FROM network_hosts WHERE scan_source = 'demo';
INSERT INTO open_ports (host_id, port, protocol, service)
SELECT id, 3389, 'tcp', 'ms-wbt-server' FROM network_hosts WHERE scan_source = 'demo';

INSERT INTO network_events (event_type, severity, source, switch_name, port_name, ip_address, mac_address, hostname, message)
VALUES
  ('link-up', 'info', 'demo', '3Com-Core-5500G', 'Port 1', '10.20.7.21', '3c:52:82:8a:11:01', 'Demo-PC-01', 'Cable connected: link-up and MAC learned'),
  ('ip-detected', 'info', 'demo', '3Com-Core-5500G', 'Port 2', '10.20.7.22', '4a:71:9d:22:44:02', 'Demo-PC-02', 'ARP detected new IP address'),
  ('link-down', 'warning', 'demo', 'TP-Link-T1600G-52PS', 'Port 3', '10.20.7.23', '00:16:35:bb:63:03', 'Demo-PC-03', 'Cable disconnected: link-down'),
  ('link-up', 'info', 'demo', '3Com-Core-5500G', 'Port 4', '10.20.7.63', '78:ac:c0:44:aa:04', 'Xerox-WorkCentre-6515', 'Printer connected: Xerox device detected');

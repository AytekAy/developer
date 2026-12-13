-- Demo inventory seed for NetScope
INSERT INTO devices (name, host, community, vendor, sys_name, sys_descr, status, last_seen, source)
VALUES
  ('Core-01', '10.20.0.1', 'public', 'FortiSwitch', 'Core-01', 'Demo network device', 'online', CURRENT_TIMESTAMP, 'demo'),
  ('Access-Dell-04', '10.20.0.24', 'public', 'Dell', 'Access-Dell-04', 'Demo network device', 'online', CURRENT_TIMESTAMP, 'demo'),
  ('Ruckus-WLAN-02', '10.20.0.42', 'public', 'Ruckus', 'Ruckus-WLAN-02', 'Demo network device', 'offline', CURRENT_TIMESTAMP, 'demo');

INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '1', 'Port 1', 'GE interface 1', 1000000000, '1', '1', 125700000, 98420000
FROM devices WHERE name = 'Core-01' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '2', 'Port 2', 'GE interface 2', 1000000000, '1', '1', 126400000, 98840000
FROM devices WHERE name = 'Core-01' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '3', 'Port 3', 'GE interface 3', 1000000000, '1', '1', 127100000, 99260000
FROM devices WHERE name = 'Core-01' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '4', 'Port 4', 'GE interface 4', 1000000000, '1', '1', 127800000, 99680000
FROM devices WHERE name = 'Core-01' AND source = 'demo';

INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '1', 'Port 1', 'GE interface 1', 1000000000, '1', '1', 125700000, 98420000
FROM devices WHERE name = 'Access-Dell-04' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '2', 'Port 2', 'GE interface 2', 1000000000, '1', '1', 126400000, 98840000
FROM devices WHERE name = 'Access-Dell-04' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '3', 'Port 3', 'GE interface 3', 1000000000, '1', '1', 127100000, 99260000
FROM devices WHERE name = 'Access-Dell-04' AND source = 'demo';
INSERT INTO interfaces (device_id, if_index, name, descr, speed, admin_status, oper_status, in_octets, out_octets)
SELECT id, '4', 'Port 4', 'GE interface 4', 1000000000, '1', '1', 127800000, 99680000
FROM devices WHERE name = 'Access-Dell-04' AND source = 'demo';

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
WHERE core.name = 'Core-01' AND core.source = 'demo'
  AND dell.name = 'Access-Dell-04' AND dell.source = 'demo';

INSERT INTO links (source_device_id, source_port, target_device_id, target_port, protocol)
SELECT dell.id, 'Port 12', ruckus.id, 'Port 1', 'LLDP'
FROM devices dell, devices ruckus
WHERE dell.name = 'Access-Dell-04' AND dell.source = 'demo'
  AND ruckus.name = 'Ruckus-WLAN-02' AND ruckus.source = 'demo';

INSERT INTO network_hosts (ip_address, mac_address, hostname, alive, scan_source)
VALUES
  ('18.20.0.101', '3c:52:82:8a:11:01', 'DESKTOP-FINANCE-01', 1, 'demo'),
  ('18.20.0.102', '4a:71:9d:22:44:02', 'DESKTOP-ENGINEERING', 1, 'demo'),
  ('18.20.0.103', '00:16:35:bb:63:03', 'HP-LASERJET-01', 1, 'demo'),
  ('18.20.0.104', '78:ac:c0:44:aa:04', 'WS-COMPUTER-04', 1, 'demo');

INSERT INTO arp_entries (ip_address, mac_address, interface_name, hostname, arp_type)
VALUES
  ('18.20.0.101', '3c:52:82:8a:11:01', 'Port 1', 'DESKTOP-FINANCE-01', 'dynamic'),
  ('18.20.0.102', '4a:71:9d:22:44:02', 'Port 2', 'DESKTOP-ENGINEERING', 'dynamic'),
  ('18.20.0.103', '00:16:35:bb:63:03', 'Port 3', 'HP-LASERJET-01', 'dynamic'),
  ('18.20.0.104', '78:ac:c0:44:aa:04', 'Port 4', 'WS-COMPUTER-04', 'dynamic');

INSERT INTO port_mappings (device_id, interface_id, mac_address, ip_address, hostname, vlan_id)
SELECT core.id, iface.id, '3c:52:82:8a:11:01', '18.20.0.101', 'DESKTOP-FINANCE-01', 10
FROM devices core JOIN interfaces iface ON iface.device_id = core.id
WHERE core.name = 'Core-01' AND core.source = 'demo' AND iface.name = 'Port 1';
INSERT INTO port_mappings (device_id, interface_id, mac_address, ip_address, hostname, vlan_id)
SELECT core.id, iface.id, '4a:71:9d:22:44:02', '18.20.0.102', 'DESKTOP-ENGINEERING', 20
FROM devices core JOIN interfaces iface ON iface.device_id = core.id
WHERE core.name = 'Core-01' AND core.source = 'demo' AND iface.name = 'Port 2';
INSERT INTO port_mappings (device_id, interface_id, mac_address, ip_address, hostname, vlan_id)
SELECT core.id, iface.id, '00:16:35:bb:63:03', '18.20.0.103', 'HP-LASERJET-01', 10
FROM devices core JOIN interfaces iface ON iface.device_id = core.id
WHERE core.name = 'Core-01' AND core.source = 'demo' AND iface.name = 'Port 3';
INSERT INTO port_mappings (device_id, interface_id, mac_address, ip_address, hostname, vlan_id)
SELECT core.id, iface.id, '78:ac:c0:44:aa:04', '18.20.0.104', 'WS-COMPUTER-04', 20
FROM devices core JOIN interfaces iface ON iface.device_id = core.id
WHERE core.name = 'Core-01' AND core.source = 'demo' AND iface.name = 'Port 4';

INSERT INTO open_ports (host_id, port, protocol, service)
SELECT id, 22, 'tcp', 'ssh' FROM network_hosts WHERE scan_source = 'demo';
INSERT INTO open_ports (host_id, port, protocol, service)
SELECT id, 445, 'tcp', 'microsoft-ds' FROM network_hosts WHERE scan_source = 'demo';
INSERT INTO open_ports (host_id, port, protocol, service)
SELECT id, 3389, 'tcp', 'ms-wbt-server' FROM network_hosts WHERE scan_source = 'demo';

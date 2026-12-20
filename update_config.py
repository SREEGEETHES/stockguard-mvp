import yaml
with open('config.yaml', 'r') as f:
    conf = yaml.safe_load(f)

for cam in conf['cameras']:
    cam['zone_warehouse'] = [[0, 0], [100, 0], [100, 100], [0, 100]]
    cam['zone_truck'] = [[200, 0], [300, 0], [300, 100], [200, 100]]

conf['roles'] = {
    'admin': 'admin123',
    'guard': '0000'
}

with open('config.yaml', 'w') as f:
    yaml.dump(conf, f, sort_keys=False)

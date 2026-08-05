import requests
import time

class ServerCloner:
    def __init__(self, token, delete_existing_channels=False, cooldown_roles=0.7, cooldown_channels=0.8, cooldown_other=1.0):
        self.token = token
        self.delete_existing_channels = delete_existing_channels
        self.cooldown_roles = cooldown_roles
        self.cooldown_channels = cooldown_channels
        self.cooldown_other = cooldown_other
        
        self.headers = {
            'Authorization': self.token,
            'Content-Type': 'application/json',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        self.base_url = 'https://discord.com/api/v10'

    def make_request(self, method, endpoint, data=None):
        url = f"{self.base_url}{endpoint}"
        try:
            if method == 'GET':
                response = requests.get(url, headers=self.headers)
            elif method == 'POST':
                response = requests.post(url, headers=self.headers, json=data)
            elif method == 'PATCH':
                response = requests.patch(url, headers=self.headers, json=data)
            elif method == 'DELETE':
                response = requests.delete(url, headers=self.headers)
            else:
                return None

            if response.status_code == 429:
                retry_after = response.json().get('retry_after', 5)
                print(f"Rate limit hit. Waiting {retry_after} seconds")
                time.sleep(retry_after)
                return self.make_request(method, endpoint, data)

            return response
        except Exception as e:
            print(f"Request error: {e}")
            return None

    def get_user_guilds(self):
        response = self.make_request('GET', '/users/@me/guilds')
        if response and response.status_code == 200:
            return response.json()
        return []

    def get_guild(self, guild_id):
        response = self.make_request('GET', f'/guilds/{guild_id}')
        if response and response.status_code == 200:
            return response.json()
        print(f"Error fetching guild {guild_id}: {response.status_code if response else 'No response'}")
        return None

    def get_channels(self, guild_id):
        response = self.make_request('GET', f'/guilds/{guild_id}/channels')
        if response and response.status_code == 200:
            return response.json()
        return []

    def get_roles(self, guild_id):
        response = self.make_request('GET', f'/guilds/{guild_id}/roles')
        if response and response.status_code == 200:
            return response.json()
        return []

    def create_guild(self, name):
        data = {'name': name}
        response = self.make_request('POST', '/guilds', data)
        if response and response.status_code == 201:
            return response.json()
        print(f"Error creating guild: {response.status_code if response else 'No response'}")
        return None

    def delete_channel(self, channel_id):
        response = self.make_request('DELETE', f'/channels/{channel_id}')
        return response and response.status_code == 200

    def delete_all_channels(self, guild_id):
        print("Deleting existing channels...")
        channels = self.get_channels(guild_id)
        for channel in channels:
            if self.delete_channel(channel['id']):
                print(f"Channel deleted: {channel['name']}")
            time.sleep(0.5)

    def create_role(self, guild_id, role_data):
        response = self.make_request('POST', f'/guilds/{guild_id}/roles', role_data)
        if response and response.status_code == 200:
            return response.json()
        print(f"Error creating role: {response.status_code if response else 'No response'}")
        return None

    def create_channel(self, guild_id, channel_data):
        response = self.make_request('POST', f'/guilds/{guild_id}/channels', channel_data)
        if response and response.status_code == 201:
            return response.json()
        print(f"Error creating channel: {response.status_code if response else 'No response'}")
        return None

    def update_guild(self, guild_id, data):
        response = self.make_request('PATCH', f'/guilds/{guild_id}', data)
        if response and response.status_code == 200:
            return response.json()
        print(f"Error updating guild: {response.status_code if response else 'No response'}")
        return None

    def copy_roles(self, source_guild_id, target_guild_id):
        print("Fetching source server roles...")
        source_roles = self.get_roles(source_guild_id)
        if not source_roles:
            print("Failed to fetch source roles")
            return {}

        source_roles_sorted = sorted(source_roles, key=lambda x: x['position'], reverse=True)
        role_mapping = {}

        print(f"Creating {len(source_roles_sorted)} roles...")

        for role in source_roles_sorted:
            if role['name'] == '@everyone':
                role_mapping[role['id']] = target_guild_id
                continue

            role_data = {
                'name': role['name'],
                'color': role['color'],
                'hoist': role['hoist'],
                'mentionable': role['mentionable'],
                'permissions': str(role['permissions'])
            }

            new_role = self.create_role(target_guild_id, role_data)
            if new_role:
                role_mapping[role['id']] = new_role['id']
                print(f"Role created: {role['name']}")
            else:
                print(f"Failed to create role: {role['name']}")

            time.sleep(self.cooldown_roles)

        return role_mapping

    def copy_channels(self, source_guild_id, target_guild_id, role_mapping):
        print("Fetching source server channels...")
        source_channels = self.get_channels(source_guild_id)
        if not source_channels:
            print("Failed to fetch source channels")
            return

        if self.delete_existing_channels:
            self.delete_all_channels(target_guild_id)

        categories = [ch for ch in source_channels if ch['type'] == 4]
        other_channels = [ch for ch in source_channels if ch['type'] != 4]

        category_mapping = {}

        print(f"Creating {len(categories)} categories...")
        for category in categories:
            category_data = {
                'name': category['name'],
                'type': 4,
                'position': category['position']
            }

            new_category = self.create_channel(target_guild_id, category_data)
            if new_category:
                category_mapping[category['id']] = new_category['id']
                print(f"Category created: {category['name']}")
            else:
                print(f"Failed to create category: {category['name']}")

            time.sleep(self.cooldown_channels)

        print(f"Creating {len(other_channels)} channels...")
        for channel in other_channels:
            channel_data = {
                'name': channel['name'],
                'type': channel['type'],
                'position': channel['position'],
                'topic': channel.get('topic', ''),
                'nsfw': channel.get('nsfw', False),
                'bitrate': channel.get('bitrate', 64000),
                'user_limit': channel.get('user_limit', 0),
                'rate_limit_per_user': channel.get('rate_limit_per_user', 0)
            }

            if channel.get('parent_id'):
                channel_data['parent_id'] = category_mapping.get(channel['parent_id'])

            if channel.get('permission_overwrites'):
                overwrites = []
                for overwrite in channel['permission_overwrites']:
                    new_id = role_mapping.get(overwrite['id'], overwrite['id'])
                    new_overwrite = {
                        'id': new_id,
                        'type': overwrite['type'],
                        'allow': str(overwrite['allow']),
                        'deny': str(overwrite['deny'])
                    }
                    overwrites.append(new_overwrite)
                channel_data['permission_overwrites'] = overwrites

            new_channel = self.create_channel(target_guild_id, channel_data)
            if new_channel:
                print(f"Channel created: {channel['name']} ({self.get_channel_type_name(channel['type'])})")
            else:
                print(f"Failed to create channel: {channel['name']}")

            time.sleep(self.cooldown_channels)

    def get_channel_type_name(self, channel_type):
        types = {
            0: 'Text',
            2: 'Voice',
            4: 'Category',
            5: 'Announcement',
            13: 'Stage',
            15: 'Forum',
            16: 'Media'
        }
        return types.get(channel_type, 'Unknown')

    def copy_server_settings(self, source_guild, target_guild_id):
        print("Copying server settings...")

        settings_data = {
            'name': source_guild['name'] + " (Copy)",
            'description': source_guild.get('description'),
            'verification_level': source_guild.get('verification_level', 0),
            'default_message_notifications': source_guild.get('default_message_notifications', 0),
            'explicit_content_filter': source_guild.get('explicit_content_filter', 0),
            'afk_timeout': source_guild.get('afk_timeout', 300),
            'system_channel_flags': source_guild.get('system_channel_flags', 0)
        }

        updated_guild = self.update_guild(target_guild_id, settings_data)
        if updated_guild:
            print("Server settings updated")
        else:
            print("Failed to update server settings")

    def clone_server(self, source_guild_id, target_guild_id=None, clone_type='all'):
        print("Starting clone process...")

        source_guild = self.get_guild(source_guild_id)
        if not source_guild:
            print("Failed to access source server")
            return

        print(f"Source server: {source_guild['name']}")

        if target_guild_id:
            target_guild = self.get_guild(target_guild_id)
            if not target_guild:
                print("Failed to access target server")
                return
            print(f"Target server: {target_guild['name']}")
        else:
            guild_name = f"{source_guild['name']} (Copy)"
            target_guild = self.create_guild(guild_name)
            if not target_guild:
                print("Failed to create target server")
                return
            target_guild_id = target_guild['id']
            print(f"Target server created: {target_guild['name']}")

        time.sleep(self.cooldown_other)

        role_mapping = {}
        if clone_type in ['roles', 'all']:
            role_mapping = self.copy_roles(source_guild_id, target_guild_id)
            time.sleep(self.cooldown_other)

        if clone_type in ['channels', 'all']:
            self.copy_channels(source_guild_id, target_guild_id, role_mapping)
            time.sleep(self.cooldown_other)

        if clone_type == 'all':
            self.copy_server_settings(source_guild, target_guild_id)

        print("Clone process completed")

def main():
    print("Discord Server Cloner")
    print("=" * 40)

    token = input("Token: ").strip()
    if not token:
        print("Token is required")
        return

    delete_channels = input("Delete existing channels in target? (y/n): ").strip().lower() == 'y'
    
    cloner = ServerCloner(
        token=token,
        delete_existing_channels=delete_channels,
        cooldown_roles=0.7,
        cooldown_channels=0.8,
        cooldown_other=1.0
    )

    user_guilds = cloner.get_user_guilds()
    if user_guilds:
        print("\nYour servers:")
        for i, guild in enumerate(user_guilds[:10]):
            print(f"{i+1}. {guild['name']} (ID: {guild['id']})")
    else:
        print("Could not load server list")

    source_guild_id = input("\nSource server ID: ").strip()
    if not source_guild_id:
        print("Source server ID is required")
        return

    use_existing = input("Use existing server as target? (y/n): ").strip().lower()
    target_guild_id = None

    if use_existing == 'y':
        target_guild_id = input("Target server ID: ").strip()
        if not target_guild_id:
            print("Target server ID is required")
            return

    print("\nClone options:")
    print("1 - Everything (roles, channels, settings)")
    print("2 - Roles only")
    print("3 - Channels only")

    option = input("Select option (1-3): ").strip()

    if option == '1':
        clone_type = 'all'
    elif option == '2':
        clone_type = 'roles'
    elif option == '3':
        clone_type = 'channels'
    else:
        print("Invalid option")
        return

    print(f"\nClone type: {clone_type}")
    confirm = input("Continue? (y/n): ").strip().lower()

    if confirm != 'y':
        print("Operation cancelled")
        return

    cloner.clone_server(source_guild_id, target_guild_id, clone_type)

if __name__ == "__main__":
    main()

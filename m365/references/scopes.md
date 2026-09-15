# Microsoft Graph delegated scopes

Used by `scripts/m365_login.py` (via `load_all_scopes()`) when no `--scopes`
are passed. The downloader CLI additionally needs the transcript scopes
below; merge them into the saved token rather than replacing the scope list.

- Calendars.ReadWrite
- CallTranscripts.Read.All
- ChannelMessage.Read.All
- ChannelMessage.ReadWrite
- ChannelMessage.Send
- Channel.ReadBasic.All
- ChannelMember.ReadWrite.All
- Chat.ReadWrite
- Chat.ReadWrite.All
- email
- Files.ReadWrite
- Files.ReadWrite.All
- Mail.Read
- Mail.Read.Shared
- Mail.ReadBasic
- Mail.ReadBasic.Shared
- Mail.ReadWrite
- MailboxFolder.Read
- MailboxSettings.ReadWrite
- OnlineMeetingArtifact.Read.All
- OnlineMeetingRecording.Read.All
- OnlineMeetings.Read
- OnlineMeetings.ReadWrite
- OnlineMeetingTranscript.Read.All
- Presence.ReadWrite
- Sites.Read.All
- TeamSettings.ReadWrite.All
- User.Read

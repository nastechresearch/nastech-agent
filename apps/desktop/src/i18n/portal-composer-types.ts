/** The simplified composer's copy contract (HADESK-378), kept out of the line-capped `types.ts`. */
export interface PortalComposerCopy {
  messageNastech: string
  /** The rotating starter lines, each rendered with this chat's agent display name. */
  portalPlaceholders: readonly ((agent: string) => string)[]
  talkToNastech: string
  dictate: string
  cancelDictation: string
  stopAndSend: string
  dictationStarted: string
  dictationAdded: string
  dictationCanceled: string
  nastechWorking: string
  stopAnnouncement: string
  nastechListening: (agent: string) => string
  nastechTalking: (agent: string) => string
  announceListening: (agent: string) => string
  announceTalking: (agent: string) => string
  nastechMuted: (agent: string) => string
  voiceConversationEnded: string
  fileAdded: (name: string) => string
  voiceOptions: string
  voiceSettings: string
  wakeWordLabel: string
  wakeWordHint: (phrase: string) => string
  addFilesOrLinks: string
  filesAndPhotos: string
  link: string
  attachTipSimple: (paste: string) => string
  attachTipAdvanced: string
  moreOptions: string
  changeModel: string
  queuedForRun: string
}

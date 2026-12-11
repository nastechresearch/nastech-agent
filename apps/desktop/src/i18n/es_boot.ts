import type { TranslationOverrides } from './define-locale'

// The boot screen's copy (including the update-hold screen), composed by es.ts.
export const esBoot = {
  boot: {
    ready: 'Nastech Desktop está listo',
    loadingDesktopHeadline: 'Cargando la app de escritorio…',
    loadingSubtitle: 'Se abrirá aquí en cuanto tu agente esté listo. Esto puede tardar un momento.',
    desktopBootFailedWithMessage: message => `Falló el arranque del escritorio: ${message}`,
    steps: {
      connectingGateway: 'Conectando el gateway de escritorio en vivo',
      loadingSettings: 'Cargando la configuración de Nastech',
      loadingSessions: 'Cargando sesiones recientes',
      retryingRemoteBackend: 'Reconectando al backend remoto de Nastech…',
      startingDesktopConnection: 'Iniciando la conexión de escritorio',
      startingNastechDesktop: 'Iniciando Nastech Desktop…'
    },
    // Los textos de arranque de la Webapp: una pestaña del navegador no nombra la app de escritorio (lib/boot-copy).
    webapp: {
      ready: 'Nastech está listo',
      loadingHeadline: 'Cargando la app web…',
      steps: {
        startingConnection: 'Iniciando la conexión',
        startingNastech: 'Iniciando Nastech…'
      }
    },
    errors: {
      backgroundExited:
        'El servicio que ejecuta tus chats se cerró de forma inesperada. Reinícialo para continuar; tus chats y ajustes están a salvo.',
      backgroundExitedDuringStartup: 'Nastech se detuvo justo después de iniciarse.',
      backendStopped: 'Nastech dejó de funcionar en segundo plano',
      restartNastech: 'Reiniciar Nastech',
      openLogs: 'Abrir registros',
      desktopBootFailed: 'Nastech no pudo iniciarse',
      gatewayConnectionLost: 'Nastech perdió la conexión',
      gatewayConnectionLostDetail:
        'Seguimos intentando reconectar. Puedes seguir leyendo y escribiendo borradores. Si continúa, reconecta ahora o revisa los ajustes de conexión.',
      reconnectNow: 'Reconectar ahora',
      connectionSettings: 'Configuración de conexión',
      gatewaySignInRequired: 'Tu Nastech remoto cerró tu sesión',
      gatewaySignInRequiredDetail: 'Vuelve a iniciar sesión para reconectar. Tus chats y ajustes están a salvo.',
      signInAgain: 'Volver a iniciar sesión',
      ipcBridgeUnavailable: 'Nastech Desktop no pudo comunicarse con su propia capa en segundo plano. Reinicia la app.'
    },
    causes: {
      exitedEarly: 'El servicio en segundo plano de Nastech se detuvo justo después de iniciarse.',
      timedOut: 'El servicio en segundo plano de Nastech no respondió a tiempo.',
      permission: 'Nastech no pudo escribir en su carpeta de datos (problema de permisos).',
      diskFull: 'El disco está lleno, así que Nastech no pudo iniciarse.',
      portInUse: 'Otro programa está usando el puerto de red que necesita Nastech.',
      installMissing: 'Falta parte de la instalación de Nastech. Elige Reparar instalación para restaurarla.'
    },
    failure: {
      title: 'Nastech no pudo iniciarse',
      description:
        'El servicio en segundo plano de Nastech no arrancó. Prueba uno de los pasos de recuperación de abajo. Nada de esto elimina tus chats ni tus ajustes.',
      details: 'Detalles',
      remoteTitle: 'Se requiere iniciar sesión en el gateway remoto',
      remoteDescription:
        'Tu sesión del gateway remoto caducó. Inicia sesión de nuevo para reconectar. Esto no elimina tus chats ni tu configuración.',
      retry: 'Reintentar',
      repairInstall: 'Reparar instalación',
      useLocalGateway: 'Usar gateway local',
      gatewaySettings: 'Configuración del gateway',
      back: 'Atrás',
      openLogs: 'Abrir registros',
      repairHint: 'La reparación vuelve a ejecutar el instalador y puede tardar unos minutos en una máquina nueva.',
      remoteSignInHint: signInLabel =>
        `Cierra la sesión guardada del navegador remoto y abre ${signInLabel}. Usa el gateway local para cambiar al backend incluido.`,
      signOutAndSignIn: 'Cerrar sesión e iniciar sesión',
      remoteFailureHint: 'Revisa la URL e inicia sesión en Configuración del gateway, o cambia al gateway local.',
      cloudDownTitle: 'El agente de Nastech Cloud no está disponible',
      cloudDownDescription:
        'El agente en la nube administrado por Nastech al que se conecta este gateway devuelve un error de servidor. No se puede reiniciar desde aquí: revisa su estado, cambia al gateway local o pide ayuda.',
      cloudDownHint:
        'Los botones de abajo abren el Nastech Portal (estado y controles de la instancia) y nuestro Discord para obtener ayuda.',
      cloudDownCheckPortal: 'Ver el estado en el Portal',
      cloudDownDiscord: 'Pedir ayuda en Discord',
      hideRecentLogs: 'Ocultar registros recientes',
      showRecentLogs: 'Mostrar registros recientes',
      signedInTitle: 'Sesión iniciada',
      signedInMessage: 'Reconectando con el gateway remoto…',
      signInIncompleteTitle: 'Inicio de sesión incompleto',
      signInIncompleteMessage: 'La ventana de inicio de sesión se cerró antes de que terminara la autenticación.',
      browserSignInIncompleteMessage: 'El inicio de sesión no se completó en el navegador.',
      signInFailed: 'No se pudo iniciar sesión',
      signInToRemoteGateway: 'Iniciar sesión en el gateway remoto',
      signInWithProvider: provider => `Iniciar sesión con ${provider}`,
      identityProvider: 'tu proveedor de identidad'
    },
    updateHold: {
      title: 'Una actualización anterior todavía retiene Nastech',
      titleUnverified: 'Nastech no puede confirmar que la última actualización terminó',
      description:
        'Nastech espera antes de iniciar para no cargar archivos que una actualización quizá todavía esté cambiando. Se inicia solo en cuanto termine la retención.',
      heldByProcess: pid =>
        `La actualización (proceso ${pid}) terminó, pero un proceso que inició todavía retiene la instalación de Nastech.`,
      heldUnknown: 'Una actualización terminó, pero un proceso que inició todavía retiene la instalación de Nastech.',
      unverified:
        'El asistente de actualización no pudo comprobar quién tiene la instalación de Nastech. Nastech sigue comprobando.',
      since: time => `Esperando desde ${time}`,
      lastChecked: time => `Última comprobación ${time}`,
      recoveryHint:
        'Esto suele resolverse en unos minutos. Si no: cierra Nastech, termina los procesos git o nastech que queden (o reinicia el equipo) y vuelve a abrir Nastech.',
      checkAgain: 'Comprobar de nuevo',
      quit: 'Salir de Nastech',
      openLogs: 'Abrir registros',
      startAnyway: 'Iniciar de todos modos…',
      confirmTitle: '¿Iniciar Nastech mientras la actualización todavía lo retiene?',
      confirmBody:
        'El proceso de actualización restante quizá siga cambiando archivos de Nastech. Iniciar ahora puede cargar una instalación a medio actualizar, que puede no funcionar hasta que vuelvas a ejecutar la actualización. Nastech registra esta decisión y deja el marcador de actualización en su lugar.',
      confirmKeepWaiting: 'Seguir esperando',
      confirmStart: 'Iniciar de todos modos',
      startAnywayRefused:
        'Lo que retiene la instalación cambió antes de que Nastech pudiera iniciar. Revísalo e inténtalo de nuevo.'
    }
  }
} satisfies Pick<TranslationOverrides, 'boot'>

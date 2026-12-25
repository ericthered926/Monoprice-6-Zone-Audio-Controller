1.3.2 (12/24/26) - Remove the Do Not Disturb switches added in 1.3.1, the sensors stay
1.3.1 (12/24/26) - Add a Do Not Disturb switch for each zone
1.3.1 (12/24/26) - Fix downloading diagnostics while the integration is disabled or can't connect
1.3.0 (12/24/26) - Read all zones of a unit with one request, and update all entities of a zone at once
1.3.0 (12/24/26) - Show zones as unavailable when the amplifier doesn't answer, and reconnect automatically
1.3.0 (12/24/26) - Add reconfiguring the serial port and downloading diagnostics
1.3.0 (12/24/26) - Keep snapshots across restarts
1.3.0 (12/24/26) - set_balance, set_bass and set_treble are neutral without a level, set_balance was hard left
1.3.0 (12/24/26) - Add names and sliders for the services
1.3.0 (12/24/26) - Limit the bass and treble sliders to the 0-14 the amplifier accepts (7 is flat)
1.3.0 (12/24/26) - Show the current sound mode, based on the bass level
1.3.0 (12/24/26) - Fix setup on Home Assistant 2026.12 (now the minimum version)
1.3.0 (12/24/26) - Restore the monoprice_custom domain, which 1.2.4 had changed to monoprice. Coming from 1.2.4, the integration has to be added again
1.3.0 (12/24/26) - Keep existing devices when upgrading from 1.2.3 or older
1.3.0 (12/24/26) - Fix the options dialog and use pymonoprice 0.6.1
4/24/22 - Fix balance controls on number entitys and monoprice_custom.set_balance
4/24/22 - Fix balance range monoprice_custom.set_balance from 1-19 to 0-20
4/24/22 - Disable zones 10, 20, 30 by default, there seems to be some issues with these zones. Enable with caution.
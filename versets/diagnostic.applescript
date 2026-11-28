-- Diagnostic : ce que le programme « voit » dans ProPresenter (menus Bible, boutons, champs).
set out to ""
try
	set v to version of application "ProPresenter"
	set out to out & "ProPresenter version : " & v & linefeed
on error e
	set out to out & "ProPresenter : introuvable (" & e & ")" & linefeed
	return out
end try
tell application "ProPresenter" to activate
delay 0.8
tell application "System Events" to tell process "ProPresenter"
	set out to out & "Au premier plan : " & (frontmost as text) & linefeed
	set out to out & "Fenêtres : " & (count of windows) & linefeed
	repeat with w in windows
		try
			set out to out & "  - " & (name of w) & linefeed
		end try
	end repeat
	set out to out & "Menus contenant « ible » :" & linefeed
	repeat with mbi in (menu bar items of menu bar 1)
		try
			repeat with mi in (menu items of menu 1 of mbi)
				try
					set n to name of mi
					if n is not missing value and n contains "ible" then set out to out & "  - " & (name of mbi) & " → " & n & linefeed
				end try
			end repeat
		end try
	end repeat
	if (count of windows) > 0 then
		set out to out & "Champs de texte et boutons « bible » de la fenêtre 1 :" & linefeed
		set file_ to {window 1}
		set n to 0
		repeat while (count of file_) > 0 and n < 5000
			set e to item 1 of file_
			set file_ to rest of file_
			set enfants to {}
			try
				set enfants to UI elements of e
			end try
			repeat with c in enfants
				set n to n + 1
				try
					set r to role of c
					set idf to ""
					try
						set idf to value of attribute "AXIdentifier" of c
					end try
					if idf is missing value then set idf to ""
					if r is "AXTextField" then
						set ph to ""
						try
							set ph to value of attribute "AXPlaceholderValue" of c
						end try
						if ph is missing value then set ph to ""
						set out to out & "  champ  | indicatif=" & ph & " | id=" & idf & linefeed
					else if r is "AXButton" and (idf contains "ible") then
						set out to out & "  bouton | id=" & idf & linefeed
					end if
				end try
				set end of file_ to contents of c
			end repeat
		end repeat
		set out to out & "(" & n & " éléments parcourus)" & linefeed
	end if
end tell
return out

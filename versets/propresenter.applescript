-- Tape une référence biblique dans la barre de versets de ProPresenter.
-- Usage : osascript propresenter.applescript "Jean 3:16" [entree=1] [rendre_focus=1] [fichier_cache]
-- Sortie : "OK <valeur du champ>|<chemin>" ou une erreur.
-- Le chemin (indices des éléments depuis la fenêtre) est mémorisé par l'appelant et renvoyé
-- en argument suivant : on retrouve alors la barre instantanément, sans parcourir toute la fenêtre.
property cheminConnu : ""
property cheminTrouve : ""

on run argv
	set laRef to item 1 of argv
	set appuyerEntree to true
	if (count of argv) > 1 then set appuyerEntree to ((item 2 of argv) is "1")
	set rendreFocus to true
	if (count of argv) > 2 then set rendreFocus to ((item 3 of argv) is "1")
	set cheminConnu to ""
	if (count of argv) > 3 then set cheminConnu to item 4 of argv
	set cheminTrouve to ""

	-- Application au premier plan avant, pour lui rendre la main après
	set appAvant to ""
	try
		tell application "System Events" to set appAvant to name of first application process whose frontmost is true
	end try

	tell application "ProPresenter" to activate
	set resultat to ""
	set derniereErreur to ""
	-- ProPresenter redessine son interface en permanence : un élément peut disparaître pendant
	-- qu'on parcourt la fenêtre. On réessaie donc plusieurs fois.
	repeat with essai from 1 to 4
		try
			set resultat to my taper(laRef, appuyerEntree)
			exit repeat
		on error msg number num
			set derniereErreur to msg & " (" & num & ")"
			-- Pas d'autorisation Accessibilité : inutile d'insister. (Le code -1719 sert aussi à
			-- « index non valable », d'où le test sur le message.)
			if msg contains "accès d’aide" or msg contains "assistive access" or num is -25211 then exit repeat
			delay 0.4
		end try
	end repeat

	if rendreFocus and appAvant is not "" and appAvant is not "ProPresenter" then
		try
			tell application appAvant to activate
		end try
	end if
	if resultat is "" then error "ERREUR " & derniereErreur
	return "OK " & resultat & "|" & cheminTrouve
end run

on taper(laRef, appuyerEntree)
	tell application "System Events" to tell process "ProPresenter"
		set essais to 0
		repeat until frontmost or essais > 40
			delay 0.05
			set essais to essais + 1
		end repeat
		-- Juste après l'activation, la fenêtre peut ne pas être encore accessible
		set essais to 0
		repeat while (count of windows) is 0 and essais < 30
			if essais is 10 then tell application "ProPresenter" to reopen
			delay 0.1
			set essais to essais + 1
		end repeat
		if (count of windows) is 0 then error "aucune fenêtre ProPresenter ouverte" number -9001

		set champ to my trouverChamp(window 1)
		if champ is missing value then
			-- Vue Bibles pas affichée : on essaie, dans l'ordre, le bouton Bible de la barre
			-- d'outils, puis tout menu « Bible… » (quelle que soit la langue), puis ⌃B.
			set tentatives to {}
			repeat with methode in {"bouton", "menu", "raccourci"}
				set m to methode as text
				set fait to false
				if m is "bouton" then
					set bouton to my chercherBoutonBible(window 1)
					if bouton is not missing value then
						click bouton
						set fait to true
					end if
				else if m is "menu" then
					set fait to my cliquerMenuBibles()
				else
					keystroke "b" using control down
					set fait to true
				end if
				if fait then
					set end of tentatives to m
					repeat 8 times
						delay 0.25
						set champ to my trouverChamp(window 1)
						if champ is not missing value then exit repeat
					end repeat
					if champ is not missing value then exit repeat
				end if
			end repeat
			if champ is missing value then
				set AppleScript's text item delimiters to ", "
				set t to tentatives as text
				set AppleScript's text item delimiters to ""
				error "barre de versets introuvable (essayé : " & t & "). Ouvrez la vue Bibles de ProPresenter à la main, ou lancez : .venv/bin/python test_propresenter.py --diagnostic" number -9003
			end if
		end if

		set focused of champ to true
		delay 0.05
		-- On écrit le texte directement dans le champ : la frappe simulée transforme
		-- certaines lettres accentuées (« É » devenait « q »).
		set value of champ to laRef
		delay 0.05
		if (value of champ) is not laRef then
			keystroke "a" using command down
			keystroke laRef
		end if
		if appuyerEntree then key code 36
		delay 0.2
		set v to laRef
		try
			set v to value of champ
		end try
		return v
	end tell
end taper

-- Le champ de référence : texte indicatif « Recherche d'un manuscrit » (FR) ou « Scripture » (EN)
on estChampVersets(e)
	tell application "System Events"
		try
			if role of e is not "AXTextField" then return false
			set ph to value of attribute "AXPlaceholderValue" of e
			if ph is missing value then return false
			return (ph contains "manuscrit" or ph contains "Scripture" or ph contains "assage" or ph contains "éférence" or ph contains "eference")
		on error
			return false
		end try
	end tell
end estChampVersets

on trouverChamp(w)
	-- 1) Chemin mémorisé (rapide)
	if cheminConnu is not "" then
		try
			set e to w
			set AppleScript's text item delimiters to ","
			set indices to text items of cheminConnu
			set AppleScript's text item delimiters to ""
			tell application "System Events"
				repeat with i in indices
					set e to UI element (i as integer) of e
				end repeat
			end tell
			if my estChampVersets(e) then
				set cheminTrouve to cheminConnu
				return e
			end if
		end try
	end if
	-- 2) Parcours en largeur, en s'arrêtant dès que la barre est trouvée
	set file_ to {{w, ""}}
	set n to 0
	tell application "System Events"
		repeat while (count of file_) > 0 and n < 4000
			set {e, chemin} to item 1 of file_
			set file_ to rest of file_
			set enfants to {}
			try
				set enfants to UI elements of e
			end try
			set k to 0
			repeat with c in enfants
				set k to k + 1
				set n to n + 1
				if chemin is "" then
					set cc to (k as text)
				else
					set cc to chemin & "," & k
				end if
				if my estChampVersets(contents of c) then
					set cheminTrouve to cc
					return contents of c
				end if
				set end of file_ to {contents of c, cc}
			end repeat
		end repeat
	end tell
	return missing value
end trouverChamp

-- Clique sur le premier élément de menu dont le nom commence par « Bible » (Bibles, Bible…)
on cliquerMenuBibles()
	tell application "System Events" to tell process "ProPresenter"
		repeat with mbi in (menu bar items of menu bar 1)
			try
				repeat with mi in (menu items of menu 1 of mbi)
					try
						set n to name of mi
						if n is not missing value and n starts with "Bible" then
							click mi
							return true
						end if
					end try
				end repeat
			end try
		end repeat
	end tell
	return false
end cliquerMenuBibles

on chercherBoutonBible(w)
	tell application "System Events"
		repeat with e in (entire contents of w)
			try
				if role of e is "AXButton" then
					if (value of attribute "AXIdentifier" of e) is "MainWindowToolbar.mainView.bible" then return contents of e
				end if
			end try
		end repeat
	end tell
	return missing value
end chercherBoutonBible

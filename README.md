# projet-web-bibs-ia-26-27
Projet Web M2 BIBS-IA

Groupe 3 : Nathan BOISRON , Lénora BUGGENHOUDT , Axel DAGNAUD , Nour ETTAYEB

## Commande à réaliser pour lancer le projet

1. Créer un environnement virtuel et l'activer
2. Installer les dépendances du projet avec la commande : `pip install -r requirements.txt`
*Il faut se placer dans le dossier projet-web-bibs-ia-26-27/plasmidForge avant de lancer les commandes suivantes :*
3. Réaliser les migrations avec la commande : `python manage.py makemigrations`
4. Appliquer les migrations avec la commande : `python manage.py migrate`
5. Créer un super utilisateur avec la commande : `python manage.py createsuperuser`
6. Téléchager les données fournies avec la commande : `python manage.py load_data `
7. Ajouter la montée en charge avec la commande : `python manage.py generate_data`
8. Lancer l'application avec la commande : `python manage.py runserver`


26/10 : L - Création home page Plasmid Forges
    + applications simulator et designer
    + Liens vers les homepages de simulator et designer (option : Création de template de campagnes ?)
    
28/10 : L - Création structure des views de Simulator

Fonctionnalités du site (/!\ pas réalisées pour le moment mais structure views crée):
Connexion :
	- Login
	- Create account
Simulator : 
 	- Find/téléchargement de templates de campagne
 	- Simulation de campagnes
	- Fin/télécharger public plasmids collections
Designer :
	- option création de templates de campagnes


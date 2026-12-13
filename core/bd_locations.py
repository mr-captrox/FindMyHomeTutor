"""Bangladesh administrative geography used by the structured location cascade.

Hierarchy: Division -> District -> Upazila/Thana -> Ward/Union -> Area.

_DATA maps division -> district -> upazila -> {"wards": [...], "areas": [...]}.
Metro districts list real thanas/upazilas and neighbourhoods; every other
district gets a "<District> Sadar" fallback upazila so the cascade works
nationwide. Users whose exact area is not listed can leave the structured
fields blank and type a free-text location instead (see forms).
"""
from __future__ import annotations

try:
    from django.utils.translation import gettext as _django_gettext

    def _(message):
        try:
            return _django_gettext(message)
        except Exception:
            return message
except Exception:  # Django not configured (standalone import) - messages stay English
    def _(message):
        return message


# Common English aliases -> canonical dataset names.
ALIASES = {
    'chittagong': 'Chattogram',
    'comilla': 'Cumilla',
    'bogura': 'Bogura',
    'bogra': 'Bogura',
    'jessore': 'Jashore',
    'barisal': 'Barishal',
    'coxs bazar': "Cox's Bazar",
    'cox bazar': "Cox's Bazar",
}

_DEFAULT_WARDS = [f'Ward {i}' for i in range(1, 7)]


def _e(wards, areas):
    return {'wards': list(wards) if wards else list(_DEFAULT_WARDS), 'areas': list(areas)}


# division -> district -> upazila/thana -> {"wards": [...], "areas": [...]}
_DATA = {
    'Dhaka': {
        'Dhaka': {
            'Dhanmondi': _e(['Ward 14', 'Ward 15', 'Ward 27'], ['Dhanmondi', 'Kalabagan', 'Hazaribagh', 'Zigatola']),
            'Gulshan': _e(['Ward 18', 'Ward 19', 'Ward 20'], ['Gulshan 1', 'Gulshan 2', 'Banani', 'Baridhara', 'Niketon']),
            'Mirpur': _e(['Ward 1', 'Ward 2', 'Ward 3', 'Ward 4'], ['Mirpur 1', 'Mirpur 2', 'Mirpur 10', 'Pallabi', 'Kazipara', 'Shah Ali']),
            'Uttara': _e(['Ward 1', 'Ward 52', 'Ward 53', 'Ward 54'], ['Uttara Sector 3', 'Uttara Sector 4', 'Uttara Sector 6', 'Uttara Sector 7', 'Uttara Sector 11', 'Uttara Sector 13']),
            'Mohammadpur': _e(['Ward 31', 'Ward 32', 'Ward 33'], ['Mohammadpur', 'Lalmatia', 'Iqbal Road', 'Bosila']),
            'Tejgaon': _e(['Ward 24', 'Ward 25'], ['Tejgaon', 'Hatirjheel', 'Farmgate']),
            'Ramna': _e(['Ward 16', 'Ward 17'], ['Ramna', 'Shahbagh', 'New Market']),
            'Motijheel': _e(['Ward 9', 'Ward 10'], ['Motijheel', 'Dilkusha', 'Arambagh']),
            'Badda': _e(['Ward 37', 'Ward 38'], ['Badda', 'Madani Avenue', 'Aftabnagar']),
            'Rampura': _e(['Ward 22', 'Ward 23'], ['Rampura', 'Malibagh', 'Banasree']),
            'Khilgaon': _e(['Ward 1', 'Ward 2', 'Ward 3'], ['Khilgaon', 'Goraiya', 'Tilpapara']),
            'Jatrabari': _e(['Ward 48', 'Ward 49', 'Ward 50'], ['Jatrabari', 'Matuail', 'Demra']),
            'Lalbagh': _e(['Ward 26', 'Ward 28'], ['Lalbagh', 'Azimpur', 'Chankharpul']),
            'Paltan': _e(['Ward 12', 'Ward 13'], ['Paltan', 'Purana Paltan', 'Naya Paltan']),
            'Keraniganj': _e(None, ['Keraniganj', 'Kadamtali', 'Bhashantek']),
        },
        'Gazipur': {
            'Gazipur Sadar': _e(None, ['Gazipur Sadar', 'Board Bazar', 'Bof']),
            'Tongi': _e(['Ward 1', 'Ward 2', 'Ward 3', 'Ward 47', 'Ward 48'], ['Tongi', 'Station Road', 'Hossain Market']),
            'Kaliakair': _e(None, ['Kaliakair', 'Safari Park Area']),
            'Kapasia': _e(None, ['Kapasia', 'Tok']),
            'Sreepur': _e(None, ['Sreepur', 'Mawna']),
        },
        'Narayanganj': {
            'Narayanganj Sadar': _e(None, ['Chashara', 'Masdair', 'Chashara Mor', 'DB Road']),
            'Bandar': _e(None, ['Bandar', 'Nabiganj']),
            'Fatullah': _e(None, ['Fatullah', 'Sanarpar', 'Enayetnagar']),
            'Araihazar': _e(None, ['Araihazar']),
            'Sonargaon': _e(None, ['Sonargaon', 'Panam City']),
            'Rupganj': _e(None, ['Rupganj', 'Kanchan']),
        },
        'Tangail': {
            'Tangail Sadar': _e(None, ['Tangail Sadar', 'Santosh']),
            'Mirzapur': _e(None, ['Mirzapur']),
            'Sakhipur': _e(None, ['Sakhipur']),
            'Kalihati': _e(None, ['Kalihati']),
        },
        'Narsingdi': {
            'Narsingdi Sadar': _e(None, ['Narsingdi Sadar', 'Helokandi']),
            'Palash': _e(None, ['Palash', 'Ghorashal']),
            'Raipura': _e(None, ['Raipura']),
        },
        'Kishoreganj': {
            'Kishoreganj Sadar': _e(None, ['Kishoreganj Sadar', 'Niamatpur']),
            'Bhairab': _e(None, ['Bhairab', 'Bhairab Bazar']),
            'Bajitpur': _e(None, ['Bajitpur', 'Sarar Char']),
        },
        'Manikganj': {
            'Manikganj Sadar': _e(None, ['Manikganj Sadar']),
            'Saturia': _e(None, ['Saturia']),
            'Ghior': _e(None, ['Ghior']),
        },
        'Munshiganj': {
            'Munshiganj Sadar': _e(None, ['Munshiganj Sadar', 'Muktarpur']),
            'Sirajdikhan': _e(None, ['Sirajdikhan']),
            'Lohajang': _e(None, ['Lohajang']),
        },
        'Faridpur': {
            'Faridpur Sadar': _e(None, ['Faridpur Sadar', 'Turtoos']),
            'Bhanga': _e(None, ['Bhanga']),
            'Boalmari': _e(None, ['Boalmari']),
        },
        'Gopalganj': {
            'Gopalganj Sadar': _e(None, ['Gopalganj Sadar']),
            'Tungipara': _e(None, ['Tungipara']),
            'Kotalipara': _e(None, ['Kotalipara']),
        },
        'Madaripur': {
            'Madaripur Sadar': _e(None, ['Madaripur Sadar']),
            'Rajoir': _e(None, ['Rajoir']),
        },
        'Shariatpur': {
            'Shariatpur Sadar': _e(None, ['Shariatpur Sadar', 'Palang']),
            'Zanjira': _e(None, ['Zanjira', 'Baher Char']),
        },
        'Rajbari': {
            'Rajbari Sadar': _e(None, ['Rajbari Sadar']),
            'Pangsha': _e(None, ['Pangsha']),
        },
    },
    'Chattogram': {
        'Chattogram': {
            'Chandgaon': _e(None, ['Chandgaon', 'Bahaddarhat', 'Kalurghat']),
            'Panchlaish': _e(None, ['Panchlaish', 'GEC Circle', 'Khulshi', 'Nasirabad']),
            'Halishahar': _e(None, ['Halishahar', 'Halu']),
            'Agrabad': _e(None, ['Agrabad', 'Barisal Para', 'Helipad']),
            'Patiya': _e(None, ['Patiya']),
            'Raozan': _e(None, ['Raozan']),
            'Hathazari': _e(None, ['Hathazari']),
            'Sitakunda': _e(None, ['Sitakunda', 'Bhatiari']),
            'Mirsarai': _e(None, ['Mirsarai', 'Baraiyarhat']),
            'Anwara': _e(None, ['Anwara']),
            'Boalkhali': _e(None, ['Boalkhali']),
            'Satkania': _e(None, ['Satkania']),
            'Lohagara': _e(None, ['Lohagara']),
            'Rangunia': _e(None, ['Rangunia']),
            'Fatikchhari': _e(None, ['Fatikchhari', 'Nazirhat']),
            'Sandwip': _e(None, ['Sandwip']),
        },
        "Cox's Bazar": {
            "Cox's Bazar Sadar": _e(None, ["Cox's Bazar Sadar", 'Kolatoli', 'Laboni', 'Marine Drive']),
            'Ramu': _e(None, ['Ramu']),
            'Teknaf': _e(None, ['Teknaf', 'Saint Martin Ferry']),
            'Ukhiya': _e(None, ['Ukhiya', 'Kutupalong']),
            'Chakaria': _e(None, ['Chakaria']),
            'Maheshkhali': _e(None, ['Maheshkhali']),
        },
        'Cumilla': {
            'Cumilla Sadar': _e(None, ['Cumilla Sadar', 'Kandirpar', 'Race Course']),
            'Daudkandi': _e(None, ['Daudkandi']),
            'Homna': _e(None, ['Homna']),
            'Chandina': _e(None, ['Chandina']),
            'Barura': _e(None, ['Barura']),
            'Lalmai': _e(None, ['Lalmai']),
        },
        'Feni': {
            'Feni Sadar': _e(None, ['Feni Sadar', 'Mohipal']),
            'Sonagazi': _e(None, ['Sonagazi']),
            'Parshuram': _e(None, ['Parshuram']),
            'Chhagalnaiya': _e(None, ['Chhagalnaiya']),
        },
        'Noakhali': {
            'Noakhali Sadar': _e(None, ['Maijdee', 'Noakhali Sadar']),
            'Begumganj': _e(None, ['Begumganj', 'Chowmuhani']),
            'Subarnachar': _e(None, ['Subarnachar']),
            'Senbagh': _e(None, ['Senbagh']),
            'Companyganj': _e(None, ['Companyganj', 'Bashurhat']),
        },
        'Brahmanbaria': {
            'Brahmanbaria Sadar': _e(None, ['Brahmanbaria Sadar']),
            'Kasba': _e(None, ['Kasba']),
            'Akhaura': _e(None, ['Akhaura']),
            'Sarail': _e(None, ['Sarail']),
            'Nabinagar': _e(None, ['Nabinagar']),
        },
        'Chandpur': {
            'Chandpur Sadar': _e(None, ['Chandpur Sadar']),
            'Haziganj': _e(None, ['Haziganj']),
            'Shahrasti': _e(None, ['Shahrasti']),
            'Matlab': _e(None, ['Matlab']),
        },
        'Lakshmipur': {
            'Lakshmipur Sadar': _e(None, ['Lakshmipur Sadar']),
            'Raipur': _e(None, ['Raipur']),
            'Ramganj': _e(None, ['Ramganj']),
            'Kamalnagar': _e(None, ['Kamalnagar']),
        },
        'Khagrachari': {
            'Khagrachari Sadar': _e(None, ['Khagrachari Sadar']),
            'Dighinala': _e(None, ['Dighinala']),
        },
        'Bandarban': {
            'Bandarban Sadar': _e(None, ['Bandarban Sadar']),
            'Thanchi': _e(None, ['Thanchi', 'Tindu']),
            'Lama': _e(None, ['Lama', 'Alikadam']),
        },
        'Rangamati': {
            'Rangamati Sadar': _e(None, ['Rangamati Sadar', 'Kaptai']),
            'Balukhali': _e(None, ['Balukhali']),
            'Baghaichhari': _e(None, ['Baghaichhari']),
        },
    },
    'Rajshahi': {
        'Rajshahi': {
            'Boalia': _e(None, ['Shaheb Bazar', 'Boalia', 'Court Mor']),
            'Rajpara': _e(None, ['Rajpara', 'Laxmipur', 'Terokhadia']),
            'Motihar': _e(None, ['Motihar', 'Kazla', 'Binodpur']),
            'Shah Makhdum': _e(None, ['Shah Makhdum', 'Kashadanga']),
            'Paba': _e(None, ['Paba']),
            'Godagari': _e(None, ['Godagari']),
            'Tanore': _e(None, ['Tanore']),
            'Charghat': _e(None, ['Charghat']),
            'Bagha': _e(None, ['Bagha']),
            'Durgapur': _e(None, ['Durgapur']),
            'Putia': _e(None, ['Putia']),
        },
        'Bogura': {
            'Bogura Sadar': _e(None, ['Bogura Sadar', 'Satmatha', 'Banani Bogura', 'Sherpur Road']),
            'Shibganj': _e(None, ['Shibganj']),
            'Sherpur': _e(None, ['Sherpur']),
            'Dupchanchia': _e(None, ['Dupchanchia']),
            'Sariakandi': _e(None, ['Sariakandi']),
        },
        'Pabna': {
            'Pabna Sadar': _e(None, ['Pabna Sadar']),
            'Ishwardi': _e(None, ['Ishwardi']),
            'Sujanagar': _e(None, ['Sujanagar']),
            'Bhangura': _e(None, ['Bhangura']),
            'Chatmohar': _e(None, ['Chatmohar']),
        },
        'Sirajganj': {
            'Sirajganj Sadar': _e(None, ['Sirajganj Sadar']),
            'Ullahpara': _e(None, ['Ullahpara']),
            'Raiganj': _e(None, ['Raiganj']),
            'Tarash': _e(None, ['Tarash']),
        },
        'Natore': {
            'Natore Sadar': _e(None, ['Natore Sadar', 'Lalpur Road']),
            'Singra': _e(None, ['Singra']),
            'Lalpur': _e(None, ['Lalpur']),
            'Bagatipara': _e(None, ['Bagatipara']),
        },
        'Naogaon': {
            'Naogaon Sadar': _e(None, ['Naogaon Sadar']),
            'Sapahar': _e(None, ['Sapahar']),
            'Porsha': _e(None, ['Porsha']),
            'Manda': _e(None, ['Manda']),
            'Raninagar': _e(None, ['Raninagar']),
        },
        'Joypurhat': {
            'Joypurhat Sadar': _e(None, ['Joypurhat Sadar']),
            'Kalai': _e(None, ['Kalai']),
            'Khetlal': _e(None, ['Khetlal']),
            'Akkelpur': _e(None, ['Akkelpur']),
        },
        'Chapainawabganj': {
            'Nawabganj Sadar': _e(None, ['Nawabganj Sadar', 'Nawdanga']),
            'Shibganj': _e(None, ['Shibganj']),
            'Gomastapur': _e(None, ['Gomastapur']),
            'Nachole': _e(None, ['Nachole']),
        },
    },
    'Rangpur': {
        'Rangpur': {
            'Rangpur Sadar': _e(None, ['Rangpur Sadar', 'Jahaj Company Mor', 'Lalbagh', 'Modern Mor', 'Shapaihat']),
            'Mithapukur': _e(None, ['Mithapukur']),
            'Badarganj': _e(None, ['Badarganj']),
            'Gangachhara': _e(None, ['Gangachhara']),
            'Pirgachha': _e(None, ['Pirgachha']),
            'Kaunia': _e(None, ['Kaunia']),
        },
        'Dinajpur': {
            'Dinajpur Sadar': _e(None, ['Dinajpur Sadar']),
            'Birampur': _e(None, ['Birampur']),
            'Parbatipur': _e(None, ['Parbatipur']),
            'Fulbari': _e(None, ['Fulbari']),
            'Chirirbandar': _e(None, ['Chirirbandar']),
            'Ghoraghat': _e(None, ['Ghoraghat']),
        },
        'Kurigram': {
            'Kurigram Sadar': _e(None, ['Kurigram Sadar']),
            'Phulbari': _e(None, ['Phulbari']),
            'Ulipur': _e(None, ['Ulipur']),
            'Chilmari': _e(None, ['Chilmari']),
            'Rajarhat': _e(None, ['Rajarhat']),
            'Nageshwari': _e(None, ['Nageshwari']),
        },
        'Gaibandha': {
            'Gaibandha Sadar': _e(None, ['Gaibandha Sadar']),
            'Palashbari': _e(None, ['Palashbari']),
            'Gobindaganj': _e(None, ['Gobindaganj']),
            'Sundarganj': _e(None, ['Sundarganj']),
            'Sadullapur': _e(None, ['Sadullapur']),
        },
        'Nilphamari': {
            'Nilphamari Sadar': _e(None, ['Nilphamari Sadar']),
            'Saidpur': _e(None, ['Saidpur']),
            'Jaldhaka': _e(None, ['Jaldhaka']),
            'Domar': _e(None, ['Domar']),
        },
        'Lalmonirhat': {
            'Lalmonirhat Sadar': _e(None, ['Lalmonirhat Sadar']),
            'Aditmari': _e(None, ['Aditmari']),
            'Kaliganj': _e(None, ['Kaliganj']),
            'Hatibandha': _e(None, ['Hatibandha']),
            'Patgram': _e(None, ['Patgram']),
        },
        'Panchagarh': {
            'Panchagarh Sadar': _e(None, ['Panchagarh Sadar']),
            'Tetulia': _e(None, ['Tetulia']),
            'Boda': _e(None, ['Boda']),
            'Atwari': _e(None, ['Atwari']),
            'Debiganj': _e(None, ['Debiganj']),
        },
        'Thakurgaon': {
            'Thakurgaon Sadar': _e(None, ['Thakurgaon Sadar']),
            'Baliadangi': _e(None, ['Baliadangi']),
            'Haripur': _e(None, ['Haripur']),
            'Pirganj': _e(None, ['Pirganj']),
            'Ranishankail': _e(None, ['Ranishankail']),
        },
    },
    'Khulna': {
        'Khulna': {
            'Sonadanga': _e(None, ['Sonadanga', 'Nirala', 'Galamari']),
            'Kotwali': _e(None, ['Kotwali', 'KDA Avenue']),
            'Khalishpur': _e(None, ['Khalishpur', 'Daulatpur']),
            'Rupsha': _e(None, ['Rupsha']),
            'Dumuria': _e(None, ['Dumuria']),
            'Phultala': _e(None, ['Phultala']),
            'Terokhada': _e(None, ['Terokhada']),
            'Batiaghata': _e(None, ['Batiaghata']),
            'Boyra': _e(None, ['Boyra']),
        },
        'Jashore': {
            'Jashore Sadar': _e(None, ['Jashore Sadar', 'Ambagan', 'Station Road']),
            'Abhaynagar': _e(None, ['Abhaynagar', 'Noapara']),
            'Keshabpur': _e(None, ['Keshabpur']),
            'Manirampur': _e(None, ['Manirampur']),
            'Jhikargachha': _e(None, ['Jhikargachha']),
            'Bagherpara': _e(None, ['Bagherpara']),
        },
        'Kushtia': {
            'Kushtia Sadar': _e(None, ['Kushtia Sadar', 'Kumarkhali Mor']),
            'Kumarkhali': _e(None, ['Kumarkhali']),
            'Daulatpur': _e(None, ['Daulatpur']),
            'Mirpur': _e(None, ['Mirpur', 'Baradi']),
            'Khoksa': _e(None, ['Khoksa']),
        },
        'Bagerhat': {
            'Bagerhat Sadar': _e(None, ['Bagerhat Sadar']),
            'Chitalmari': _e(None, ['Chitalmari']),
            'Mollahat': _e(None, ['Mollahat']),
            'Fakirhat': _e(None, ['Fakirhat']),
            'Morrelganj': _e(None, ['Morrelganj']),
            'Sarankhola': _e(None, ['Sarankhola']),
        },
        'Satkhira': {
            'Satkhira Sadar': _e(None, ['Satkhira Sadar']),
            'Kaliganj': _e(None, ['Kaliganj']),
            'Tala': _e(None, ['Tala']),
            'Debhata': _e(None, ['Debhata']),
            'Assasuni': _e(None, ['Assasuni']),
            'Shyamnagar': _e(None, ['Shyamnagar']),
        },
        'Jhenaidah': {
            'Jhenaidah Sadar': _e(None, ['Jhenaidah Sadar']),
            'Shailkupa': _e(None, ['Shailkupa']),
            'Harinakunda': _e(None, ['Harinakunda']),
            'Kaliganj': _e(None, ['Kaliganj']),
            'Maheshpur': _e(None, ['Maheshpur']),
            'Kotchandpur': _e(None, ['Kotchandpur']),
        },
        'Magura': {
            'Magura Sadar': _e(None, ['Magura Sadar']),
            'Mohammadpur': _e(None, ['Mohammadpur']),
            'Shalikha': _e(None, ['Shalikha']),
            'Sreepur': _e(None, ['Sreepur']),
        },
        'Narail': {
            'Narail Sadar': _e(None, ['Narail Sadar']),
            'Lohagara': _e(None, ['Lohagara']),
            'Kalia': _e(None, ['Kalia']),
        },
        'Chuadanga': {
            'Chuadanga Sadar': _e(None, ['Chuadanga Sadar']),
            'Alamdanga': _e(None, ['Alamdanga']),
            'Damurhuda': _e(None, ['Damurhuda']),
            'Jibannagar': _e(None, ['Jibannagar']),
        },
        'Meherpur': {
            'Meherpur Sadar': _e(None, ['Meherpur Sadar']),
            'Gangni': _e(None, ['Gangni']),
            'Mujibnagar': _e(None, ['Mujibnagar']),
        },
    },
    'Barishal': {
        'Barishal': {
            'Barishal Sadar': _e(None, ['Barishal Sadar', 'Rupatali', 'Sagordi', 'Chawk Bazar', 'Natullabad']),
            'Bakerganj': _e(None, ['Bakerganj']),
            'Babuganj': _e(None, ['Babuganj']),
            'Muladi': _e(None, ['Muladi']),
            'Mehendiganj': _e(None, ['Mehendiganj']),
            'Agailjhara': _e(None, ['Agailjhara']),
            'Gournadi': _e(None, ['Gournadi']),
            'Banaripara': _e(None, ['Banaripara']),
            'Uzirpur': _e(None, ['Uzirpur']),
            'Hizla': _e(None, ['Hizla']),
        },
        'Patuakhali': {
            'Patuakhali Sadar': _e(None, ['Patuakhali Sadar']),
            'Bauphal': _e(None, ['Bauphal']),
            'Galachipa': _e(None, ['Galachipa', 'Panpara']),
            'Kalapara': _e(None, ['Kalapara', 'Kuakata Area']),
            'Dumki': _e(None, ['Dumki']),
        },
        'Barguna': {
            'Barguna Sadar': _e(None, ['Barguna Sadar']),
            'Amtali': _e(None, ['Amtali']),
            'Patharghata': _e(None, ['Patharghata']),
            'Betagi': _e(None, ['Betagi']),
            'Bamna': _e(None, ['Bamna']),
        },
        'Bhola': {
            'Bhola Sadar': _e(None, ['Bhola Sadar']),
            'Burhanuddin': _e(None, ['Burhanuddin']),
            'Lalmohan': _e(None, ['Lalmohan']),
            'Char Fasson': _e(None, ['Char Fasson']),
            'Manpura': _e(None, ['Manpura']),
        },
        'Jhalokati': {
            'Jhalokati Sadar': _e(None, ['Jhalokati Sadar']),
            'Nalchity': _e(None, ['Nalchity']),
            'Rajapur': _e(None, ['Rajapur']),
            'Kathalia': _e(None, ['Kathalia']),
        },
        'Pirojpur': {
            'Pirojpur Sadar': _e(None, ['Pirojpur Sadar']),
            'Nazirpur': _e(None, ['Nazirpur']),
            'Nesarabad': _e(None, ['Nesarabad']),
            'Bhandaria': _e(None, ['Bhandaria']),
            'Kaukhali': _e(None, ['Kaukhali']),
        },
    },
    'Sylhet': {
        'Sylhet': {
            'Sylhet Sadar': _e(None, ['Zindabazar', 'Ambarkhana', 'Tilagarh', 'Akhalia', 'Mirabazar', 'Sheikhghat', 'Subid Bazar']),
            'Dakshin Surma': _e(None, ['Dakshin Surma', 'Gotountu']),
            'Balaganj': _e(None, ['Balaganj']),
            'Beanibazar': _e(None, ['Beanibazar']),
            'Golapganj': _e(None, ['Golapganj']),
            'Kanaighat': _e(None, ['Kanaighat']),
            'Companiganj': _e(None, ['Companiganj']),
            'Gowainghat': _e(None, ['Gowainghat']),
            'Jaintiapur': _e(None, ['Jaintiapur']),
            'Fenchuganj': _e(None, ['Fenchuganj']),
        },
        'Habiganj': {
            'Habiganj Sadar': _e(None, ['Habiganj Sadar']),
            'Shayestaganj': _e(None, ['Shayestaganj']),
            'Madhabpur': _e(None, ['Madhabpur']),
            'Nabiganj': _e(None, ['Nabiganj']),
            'Chunarughat': _e(None, ['Chunarughat']),
            'Bahubal': _e(None, ['Bahubal']),
            'Lakhai': _e(None, ['Lakhai']),
            'Ajmiriganj': _e(None, ['Ajmiriganj']),
        },
        'Moulvibazar': {
            'Moulvibazar Sadar': _e(None, ['Moulvibazar Sadar']),
            'Rajnagar': _e(None, ['Rajnagar']),
            'Kulaura': _e(None, ['Kulaura']),
            'Kamalganj': _e(None, ['Kamalganj']),
            'Sreemangal': _e(None, ['Sreemangal', 'Lawachara Area']),
            'Barlekha': _e(None, ['Barlekha']),
            'Juri': _e(None, ['Juri']),
        },
        'Sunamganj': {
            'Sunamganj Sadar': _e(None, ['Sunamganj Sadar']),
            'Jagannathpur': _e(None, ['Jagannathpur']),
            'Derai': _e(None, ['Derai']),
            'Shalla': _e(None, ['Shalla']),
            'Dowarabazar': _e(None, ['Dowarabazar']),
            'Chhatak': _e(None, ['Chhatak']),
            'Jamalganj': _e(None, ['Jamalganj']),
            'Bishwamvarpur': _e(None, ['Bishwamvarpur']),
        },
    },
    'Mymensingh': {
        'Mymensingh': {
            'Mymensingh Sadar': _e(None, ['Mymensingh Sadar', 'Brahmapalli', 'Akua', 'Durgabari']),
            'Fulbaria': _e(None, ['Fulbaria']),
            'Muktagachha': _e(None, ['Muktagachha']),
            'Trishal': _e(None, ['Trishal']),
            'Bhaluka': _e(None, ['Bhaluka']),
            'Gaffargaon': _e(None, ['Gaffargaon']),
            'Ishwarganj': _e(None, ['Ishwarganj']),
            'Nandail': _e(None, ['Nandail']),
            'Gouripur': _e(None, ['Gouripur']),
            'Phulpur': _e(None, ['Phulpur']),
            'Dhobaura': _e(None, ['Dhobaura']),
            'Haluaghat': _e(None, ['Haluaghat']),
        },
        'Jamalpur': {
            'Jamalpur Sadar': _e(None, ['Jamalpur Sadar']),
            'Madarganj': _e(None, ['Madarganj']),
            'Sarishabari': _e(None, ['Sarishabari']),
            'Dewanganj': _e(None, ['Dewanganj']),
            'Islampur': _e(None, ['Islampur']),
            'Melandaha': _e(None, ['Melandaha']),
            'Baksiganj': _e(None, ['Baksiganj']),
        },
        'Netrokona': {
            'Netrokona Sadar': _e(None, ['Netrokona Sadar']),
            'Barhatta': _e(None, ['Barhatta']),
            'Durgapur': _e(None, ['Durgapur']),
            'Kendua': _e(None, ['Kendua']),
            'Khaliajuri': _e(None, ['Khaliajuri']),
            'Madan': _e(None, ['Madan']),
            'Mohanganj': _e(None, ['Mohanganj']),
        },
        'Sherpur': {
            'Sherpur Sadar': _e(None, ['Sherpur Sadar']),
            'Nalitabari': _e(None, ['Nalitabari']),
            'Sreebardi': _e(None, ['Sreebardi']),
            'Jhenaigati': _e(None, ['Jhenaigati']),
        },
    },
}


def _generic_district(district):
    return {f'{district} Sadar': _e(None, [f'{district} Sadar', f'{district} Town'])}


# Ensure every district named in a division has at least a Sadar fallback.
# (Districts present above with an empty dict get the fallback.)
for _division, _districts in list(_DATA.items()):
    for _district, _upazilas in list(_districts.items()):
        if not _upazilas:
            _districts[_district] = _generic_district(_district)


def _canon(name, options):
    """Return the canonical-cased option matching name (case-insensitive), or None."""
    if not name:
        return None
    key = str(name).strip().lower()
    key = ALIASES.get(key, key)
    for option in options:
        if option.lower() == key:
            return option
    return None


def list_divisions():
    return sorted(_DATA.keys())


def list_districts(division=''):
    canon = _canon(division, _DATA.keys())
    if not canon:
        return []
    return sorted(_DATA[canon].keys())


def list_upazilas(division='', district=''):
    district_canon = _canon(district, list_districts(division))
    if not district_canon:
        return []
    division_canon = _canon(division, _DATA.keys())
    return sorted(_DATA[division_canon][district_canon].keys())


def list_wards(division='', district='', upazila=''):
    upazila_canon = _canon(upazila, list_upazilas(division, district))
    if not upazila_canon:
        return []
    division_canon = _canon(division, _DATA.keys())
    district_canon = _canon(district, _DATA[division_canon].keys())
    return list(_DATA[division_canon][district_canon][upazila_canon]['wards'])


def list_areas(division='', district='', upazila=''):
    upazila_canon = _canon(upazila, list_upazilas(division, district))
    if not upazila_canon:
        return []
    division_canon = _canon(division, _DATA.keys())
    district_canon = _canon(district, _DATA[division_canon].keys())
    return list(_DATA[division_canon][district_canon][upazila_canon]['areas'])


def canonicalise(division='', district='', upazila='', ward_union='', area=''):
    """Best-effort canonical casing for each level (unmatched values kept as typed)."""
    division = _canon(division, _DATA.keys()) or (division or '').strip()
    if division.lower() in ALIASES:
        division = ALIASES[division.lower()]
    districts = list_districts(division)
    district = _canon(district, districts) or (district or '').strip()
    if district.lower() in ALIASES:
        district = ALIASES[district.lower()]
    upazila = _canon(upazila, list_upazilas(division, district)) or (upazila or '').strip()
    ward_union = _canon(ward_union, list_wards(division, district, upazila)) or (ward_union or '').strip()
    area = _canon(area, list_areas(division, district, upazila)) or (area or '').strip()
    return {
        'division': division,
        'district': district,
        'upazila': upazila,
        'ward_union': ward_union,
        'area': area,
    }


def validate_path(division='', district='', upazila='', ward_union='', area=''):
    """Return a list of validation errors for a (possibly partial) geo path.

    Empty path is valid (free-text location fallback). A child level may only
    be set when its parent is set, and every set value must belong to its parent.
    """
    parts = canonicalise(division, district, upazila, ward_union, area)
    errors = []
    levels = [
        ('division', parts['division'], list_divisions(), _('Division')),
        ('district', parts['district'], list_districts(parts['division']), _('District')),
        ('upazila', parts['upazila'], list_upazilas(parts['division'], parts['district']), _('Upazila/Thana')),
        ('ward_union', parts['ward_union'], list_wards(parts['division'], parts['district'], parts['upazila']), _('Ward/Union')),
        ('area', parts['area'], list_areas(parts['division'], parts['district'], parts['upazila']), _('Area')),
    ]
    parent_value = None
    parent_label = ''
    for _key, value, options, label in levels:
        if value and parent_label and parent_value is None and _key != 'division':
            # previous level was set in `levels` iteration only if truthy; handled below
            pass
        if value:
            # parent must be present for non-top levels
            idx = [lv[0] for lv in levels].index(_key)
            if idx > 0:
                parent_key = levels[idx - 1][0]
                if not parts[parent_key] and _key != 'area':
                    errors.append(_('Select %(parent)s before %(label)s.') % {'parent': levels[idx-1][3], 'label': label})
                    continue
                if not parts[parent_key] and _key == 'area':
                    # Area without upazila/ward chain: only valid if district chain present
                    if not parts['upazila']:
                        errors.append(_('Select Upazila/Thana before Area.'))
                        continue
            if value not in options:
                errors.append(_('%(label)s "%(value)s" is not valid for the selected parent location.') % {'label': label, 'value': value})
        parent_value = value or parent_value
        if value:
            parent_label = label
    return errors


def display_location(division='', district='', upazila='', ward_union='', area=''):
    parts = [area, ward_union, upazila, district, division]
    seen = []
    for part in parts:
        part = (part or '').strip()
        if part and part not in seen:
            seen.append(part)
    return ', '.join(seen)


def infer_from_text(*texts):
    """Best-effort extraction of geo parts from free text (for backfill).

    Searches area names first, then upazila, district and division, and
    fills in ancestors for anything found. Returns a canonicalise()-style dict.
    """
    haystack = ' '.join(t for t in texts if t).lower()
    if not haystack.strip():
        return {'division': '', 'district': '', 'upazila': '', 'ward_union': '', 'area': ''}

    # Flatten (area, upazila, district, division) tuples sorted by name length desc.
    leaves = []
    for division, districts in _DATA.items():
        for district, upazilas in districts.items():
            for upazila, detail in upazilas.items():
                for area in detail['areas']:
                    if area:
                        leaves.append((area, upazila, district, division))
    leaves.sort(key=lambda t: len(t[0]), reverse=True)

    found = {'division': '', 'district': '', 'upazila': '', 'ward_union': '', 'area': ''}
    for area, upazila, district, division in leaves:
        if area.lower() in haystack:
            found.update({'area': area, 'upazila': upazila, 'district': district, 'division': division})
            break

    if not found['upazila']:
        for division, districts in _DATA.items():
            hit = False
            for district, upazilas in districts.items():
                for upazila in upazilas:
                    if upazila.lower() in haystack:
                        found['upazila'] = upazila
                        found['district'] = district
                        found['division'] = division
                        hit = True
                        break
                if hit:
                    break
            if hit:
                break

    if not found['district']:
        for division, districts in _DATA.items():
            names = [(d.lower(), d) for d in districts]
            names += [(a, ALIASES[a]) for a in ALIASES if ALIASES[a] in districts]
            for needle, district in names:
                if needle in haystack:
                    found['district'] = district
                    found['division'] = division
                    break
            if found['district']:
                break

    if not found['division']:
        for division in _DATA:
            needles = [division.lower()] + [a for a, c in ALIASES.items() if c == division]
            if any(n in haystack for n in needles):
                found['division'] = division
                break

    # If only a district was found, default upazila to its Sadar entry if present.
    if found['district'] and not found['upazila']:
        upazilas = list_upazilas(found['division'], found['district'])
        sadar = _canon(f"{found['district']} Sadar", upazilas)
        if sadar:
            found['upazila'] = sadar
    return canonicalise(**found)

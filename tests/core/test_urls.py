from django.urls import reverse
from rest_framework import status

from core.models import Match, Pitch, Registration
from tests.core.conftest import make_token_client


def test_openapi_schema_and_docs_endpoints_are_accessible(api_client):
    for route_name in ("schema", "swagger-ui", "redoc"):
        res = api_client.get(reverse(route_name))
        assert res.status_code == status.HTTP_200_OK


def test_anonymous_requests_to_protected_endpoints_are_rejected(api_client):
    protected_routes = [
        reverse("auth-me"),
        reverse("pitch-list"),
        reverse("player-list"),
        reverse("match-list"),
        reverse("registration-list"),
    ]
    for path in protected_routes:
        res = api_client.get(path)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


def test_auth_register_login_me_and_logout_flow(db, api_client):
    reg_res = api_client.post(
        reverse("auth-register"),
        data={
            "username": "giulia.neri",
            "email": "giulia@example.com",
            "password": "Password123!",
            "name": "Giulia Neri",
        },
        format="json",
    )
    assert reg_res.status_code == status.HTTP_201_CREATED
    token = reg_res.data["token"]
    assert reg_res.data["user"]["username"] == "giulia.neri"
    assert reg_res.data["user"]["player"]["name"] == "Giulia Neri"

    # Login valido sia su /api/auth/login/ che su /api/auth/token/
    for route in ("auth-login", "auth-token"):
        login_res = api_client.post(
            reverse(route),
            data={"username": "giulia.neri", "password": "Password123!"},
            format="json",
        )
        assert login_res.status_code == status.HTTP_200_OK
        assert login_res.data["token"] == token

    # Credenziali errate -> 401
    bad_login = api_client.post(
        reverse("auth-login"),
        data={"username": "giulia.neri", "password": "WrongPassword!"},
        format="json",
    )
    assert bad_login.status_code == status.HTTP_401_UNAUTHORIZED

    # /api/auth/me/ con Token valido
    api_client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    me_res = api_client.get(reverse("auth-me"))
    assert me_res.status_code == status.HTTP_200_OK
    assert me_res.data["email"] == "giulia@example.com"

    # Logout invalida il token lato server
    logout_res = api_client.post(reverse("auth-logout"))
    assert logout_res.status_code == status.HTTP_204_NO_CONTENT

    after_logout = api_client.get(reverse("auth-me"))
    assert after_logout.status_code == status.HTTP_401_UNAUTHORIZED


def test_pitch_endpoints_permissions_and_crud(db, player_user, staff_user):
    player_client = make_token_client(player_user)
    staff_client = make_token_client(staff_user)

    payload = {
        "name": "Campo Sud",
        "team_size": 5,
        "price_per_player": 6,
        "available": True,
    }

    # Un giocatore normale non può creare campetti
    forbidden_create = player_client.post(reverse("pitch-list"), data=payload, format="json")
    assert forbidden_create.status_code == status.HTTP_403_FORBIDDEN

    # Il gestore (staff) può creare, aggiornare ed eliminare campetti
    created = staff_client.post(reverse("pitch-list"), data=payload, format="json")
    assert created.status_code == status.HTTP_201_CREATED
    pitch_id = created.data["id"]
    assert created.data["max_players"] == 10

    # Il giocatore autenticato può leggere lista e dettaglio
    list_res = player_client.get(reverse("pitch-list"))
    assert list_res.status_code == status.HTTP_200_OK
    assert len(list_res.data) == 1

    detail_url = reverse("pitch-detail", kwargs={"pk": pitch_id})
    assert player_client.patch(detail_url, data={"available": False}, format="json").status_code == status.HTTP_403_FORBIDDEN

    patched = staff_client.patch(detail_url, data={"available": False}, format="json")
    assert patched.status_code == status.HTTP_200_OK
    assert patched.data["available"] is False

    deleted = staff_client.delete(detail_url)
    assert deleted.status_code == status.HTTP_204_NO_CONTENT
    assert not Pitch.objects.filter(pk=pitch_id).exists()


def test_player_endpoints_permissions_and_staff_management(db, player_user, second_player_user, staff_user):
    player_client = make_token_client(player_user)
    staff_client = make_token_client(staff_user)

    assert player_client.get(reverse("player-list")).status_code == status.HTTP_200_OK

    target_url = reverse("player-detail", kwargs={"pk": second_player_user.player.pk})
    assert player_client.patch(target_url, data={"active": False}, format="json").status_code == status.HTTP_403_FORBIDDEN
    assert player_client.delete(target_url).status_code == status.HTTP_403_FORBIDDEN

    deactivated = staff_client.patch(target_url, data={"active": False}, format="json")
    assert deactivated.status_code == status.HTTP_200_OK
    assert deactivated.data["active"] is False

    reactivated = staff_client.patch(target_url, data={"active": True}, format="json")
    assert reactivated.status_code == status.HTTP_200_OK
    assert reactivated.data["active"] is True

    # I giocatori non possono essere eliminati nemmeno dal gestore (solo disattivati)
    removed = staff_client.delete(target_url)
    assert removed.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


def test_match_and_registration_endpoints_ownership_immutability_and_cancellation(
    db, pitch, player_user, second_player_user, staff_user, future_slot
):
    c_mario = make_token_client(player_user)
    c_luigi = make_token_client(second_player_user)
    c_staff = make_token_client(staff_user)

    # Creazione partita: anche se il body tenta di falsificare 'organizer', resta fissato a request.user
    create_res = c_mario.post(
        reverse("match-list"),
        data={
            "pitch": pitch.pk,
            "scheduled_at": future_slot.isoformat(),
            "organizer": second_player_user.pk,
        },
        format="json",
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    match_id = create_res.data["id"]
    assert create_res.data["organizer"] == player_user.pk
    assert create_res.data["organizer_username"] == player_user.username

    match_detail_url = reverse("match-detail", kwargs={"pk": match_id})
    # Le partite non sono modificabili via PATCH/PUT (immutabilità parziale)
    assert c_mario.patch(match_detail_url, data={}, format="json").status_code == status.HTTP_405_METHOD_NOT_ALLOWED

    # Iscrizione: anche se il body tenta di falsificare 'player', viene associato il Player di request.user
    reg_res = c_luigi.post(
        reverse("registration-list"),
        data={"match": match_id, "player": player_user.player.pk},
        format="json",
    )
    assert reg_res.status_code == status.HTTP_201_CREATED
    reg_id = reg_res.data["id"]
    assert reg_res.data["player"] == second_player_user.player.pk

    reg_detail_url = reverse("registration-detail", kwargs={"pk": reg_id})
    assert c_luigi.get(reg_detail_url).status_code == status.HTTP_200_OK
    assert c_luigi.patch(reg_detail_url, data={}, format="json").status_code == status.HTTP_405_METHOD_NOT_ALLOWED

    # Mario non può cancellare la registrazione di Luigi, né Luigi può cancellare la partita di Mario
    assert c_mario.delete(reg_detail_url).status_code == status.HTTP_403_FORBIDDEN
    assert c_luigi.delete(match_detail_url).status_code == status.HTTP_403_FORBIDDEN

    # Luigi può lasciare la partita
    assert c_luigi.delete(reg_detail_url).status_code == status.HTTP_204_NO_CONTENT
    assert not Registration.objects.filter(pk=reg_id).exists()

    # Mario (organizzatore) o lo staff possono cancellare la partita
    assert c_staff.delete(match_detail_url).status_code == status.HTTP_204_NO_CONTENT
    assert not Match.objects.filter(pk=match_id).exists()

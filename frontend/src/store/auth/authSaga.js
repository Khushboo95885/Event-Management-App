import { call, put, takeLatest, takeLeading } from "redux-saga/effects";
import { currentOrganization, login, logout, register } from "../../api/authApi";
import { clearToken, getToken, saveToken } from "../../utils/token";
import { authAnonymous, authFinished, authSuccess, fetchMeRequest, loginRequest, logoutRequest, registerRequest } from "./authSlice";

function* fetchMeWorker() {
  if (!getToken()) {
    yield put(authAnonymous());
    return;
  }
  try {
    const organization = yield call(currentOrganization);
    yield put(authSuccess(organization));
  } catch {
    yield call(clearToken);
    yield put(authAnonymous());
  }
}

function* loginWorker(action) {
  try {
    const data = yield call(login, action.payload);
    yield call(saveToken, data.access_token);
    yield put(authSuccess(data.organization));
  } catch {
    yield put(authFinished());
  }
}

function* registerWorker(action) {
  try {
    const data = yield call(register, action.payload);
    yield call(saveToken, data.access_token);
    yield put(authSuccess(data.organization));
  } catch {
    yield put(authFinished());
  }
}

function* logoutWorker() {
  try {
    yield call(logout);
  } catch {
    // The local session is cleared either way.
  }
  yield call(clearToken);
  yield put(authAnonymous());
}

export function* authSaga() {
  yield takeLatest(fetchMeRequest.type, fetchMeWorker);
  yield takeLeading(loginRequest.type, loginWorker);
  yield takeLeading(registerRequest.type, registerWorker);
  yield takeLatest(logoutRequest.type, logoutWorker);
}

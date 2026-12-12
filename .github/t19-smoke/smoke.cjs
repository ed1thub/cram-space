const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.BN332_PLAYWRIGHT || 'playwright-core');

const [baseURL, clockFile, evidence, slotsJSON] = process.argv.slice(2);
const slots = JSON.parse(slotsJSON);
const reserve = slot => '/bookings/slots/' + slot + '/reserve/';
const claim = slot => '/bookings/slots/' + slot + '/claim/';
const change = slot => '/rooms/staff/slots/' + slot + '/status/';
const release = booking => '/bookings/staff/' + booking.split('/').filter(Boolean).at(-1) + '/release/';
const button = (page, name) => page.getByRole('button', {name, exact: true});
const link = (page, name) => page.getByRole('link', {name, exact: true});
const submit = (page, action) => page.locator('form[action="' + action + '"] button');
const save = (page, file) => page.screenshot({path: path.join(evidence, file)});
const status = (page, text) => page.locator('strong', {hasText: text}).waitFor();
const message = (page, text) => page.getByText(text, {exact: true}).waitFor();

async function tabTo(page, field) {
    await field.waitFor();
    for (let index = 0; index < 130; index++) {
        if (await field.evaluate(element => element === document.activeElement)) return;
        await page.keyboard.press('Tab');
    }
    throw new Error('Keyboard could not reach ' + field);
}

async function activate(page, field) {
    await tabTo(page, field);
    await page.keyboard.press('Enter');
}

async function type(page, field, value) {
    await tabTo(page, field);
    await page.keyboard.press('Control+a');
    await page.keyboard.type(value);
}

async function dateField(page, field, value) {
    await tabTo(page, field);
    if (process.env.BN332_T19_KEYBOARD_DATES === 'DMY') {
        const [year, month, day] = value.slice(0, 10).split('-');
        await page.keyboard.type(day + month + year);
        if (value.includes('T')) {
            await page.keyboard.press('ArrowRight');
            await page.keyboard.type('1100');
            await page.keyboard.press('a');
        }
    } else {
        await field.fill(value);
    }
    assert.equal(await field.inputValue(), value);
}

async function signIn(browser, username, dashboard) {
    const page = await browser.newPage({baseURL, locale: 'en-US', viewport: {width: 1440, height: 900}});
    page.setDefaultTimeout(12000);
    await page.goto('/accounts/login/');
    await type(page, page.getByLabel('Username'), username);
    await type(page, page.getByLabel('Password'), process.env.BN332_T19_DEMO_PASSWORD);
    await activate(page, button(page, 'Sign in'));
    await page.getByRole('heading', {name: dashboard}).waitFor();
    return page;
}

async function post(page, url, form = {}) {
    const {value} = (await page.context().cookies()).find(cookie => cookie.name === 'csrftoken');
    return page.request.post(url, {form: {...form, csrfmiddlewaretoken: value}, maxRedirects: 0});
}

async function main() {
    const originalClock = await fs.readFile(clockFile, 'ascii');
    const day = originalClock.slice(0, 10);
    const setClock = time => fs.writeFile(clockFile, day + 'T' + time + originalClock.slice(-6));
    const search = '/rooms/search/?date=' + day + '&min_capacity=4';
    const api = '/api/availability/?date=' + day + '&min_capacity=4';
    const schedule = '/rooms/staff/?date=' + day;
    const browser = await chromium.launch({channel: 'chrome'});

    try {
        const owner = await signIn(browser, 'student_demo', 'Student Dashboard');
        const other = await signIn(browser, 'student_demo_2', 'Student Dashboard');
        const competitor = await signIn(browser, 'student_demo_3', 'Student Dashboard');
        const staff = await signIn(browser, 'staff_demo', 'Staff Dashboard');

        await activate(staff, link(staff, 'Staff Schedule'));
        await activate(staff, link(staff, 'Add room'));
        await type(staff, staff.getByLabel('Name'), 'T19 demo room');
        await type(staff, staff.getByLabel('Location'), 'Fictional campus');
        await type(staff, staff.getByLabel('Capacity'), '9');
        await activate(staff, button(staff, 'Save room'));
        await message(staff, 'Room added.');
        await activate(staff, link(staff, 'Edit T19 demo room, Fictional campus'));
        await type(staff, staff.getByLabel('Capacity'), '10');
        await activate(staff, button(staff, 'Save room'));
        await message(staff, 'Room updated.');
        await activate(staff, link(staff, 'Add slot'));
        await tabTo(staff, staff.getByRole('combobox'));
        await staff.keyboard.press('t');
        await staff.getByRole('option', {name: 'T19 demo room · Fictional campus', exact: true}).waitFor({state: 'attached'});
        await dateField(staff, staff.getByLabel('Start (Melbourne time)'), day + 'T11:00');
        await activate(staff, button(staff, 'Add slot'));
        await message(staff, 'Slot added.');
        await save(staff, '07-staff-room-and-slot.png');

        await activate(owner, link(owner, 'Find a study room'));
        await dateField(owner, owner.getByLabel('Date'), day);
        await type(owner, owner.getByLabel('Minimum capacity'), '10');
        await activate(owner, button(owner, 'Search'));
        await owner.getByRole('heading', {name: 'T19 demo room'}).waitFor();
        await owner.getByRole('button', {name: /Book T19 demo room, Fictional campus, at 11:00/}).waitFor();
        assert.equal(await owner.getByRole('heading', {name: 'Study Room A'}).count(), 0);
        const snapshots = {};
        async function availability(page, slot, expected, actions, evidenceKey) {
            const response = await page.request.get(api);
            assert.equal(response.status(), 200);
            const entry = (await response.json()).slots.find(value => value.id === slot);
            assert.equal(entry.availability, expected);
            assert.deepEqual(entry.eligible_actions, actions);
            assert.deepEqual(Object.keys(entry).sort(), ['id', 'room', 'starts_at', 'ends_at', 'availability', 'eligible_actions'].sort());
            assert.deepEqual(Object.keys(entry.room).sort(), ['id', 'name', 'location', 'capacity'].sort());
            snapshots[evidenceKey] = entry;
        }
        const future = (await (await owner.request.get(api)).json()).slots.find(entry => entry.room.name === 'T19 demo room').id;
        await dateField(staff, staff.getByLabel('Date'), day);
        await activate(staff, button(staff, 'Show slots'));
        await activate(staff, submit(staff, change(future)));
        await message(staff, 'Slot blocked.');
        await owner.goto(search);
        await availability(owner, future, 'Blocked', [], 'blocked');
        assert.match(await owner.locator('section').filter({has: owner.getByRole('heading', {name: 'T19 demo room'})}).innerText(), /Blocked/);
        assert.equal(await submit(owner, reserve(future)).count(), 0);
        assert.equal((await post(owner, reserve(future))).status(), 409);
        await activate(staff, submit(staff, change(future)));
        await message(staff, 'Slot reopened.');

        async function book(page, slot) {
            await page.goto(search);
            await activate(page, submit(page, reserve(slot)));
            await status(page, 'Reserved');
            return new URL(page.url()).pathname;
        }
        const cancelled = await book(owner, future);
        await other.goto(search);
        await availability(other, future, 'Taken', [], 'reserved');
        assert.equal(await submit(other, reserve(future)).count(), 0);
        assert.equal((await post(other, reserve(future))).status(), 409);
        assert.equal((await other.request.get(cancelled)).status(), 404);
        assert.equal((await post(other, cancelled + 'cancel/')).status(), 404);
        assert.equal((await other.goto('/rooms/staff/')).status(), 403);
        await save(other, '08-student-staff-access-denied.png');
        await owner.goto(cancelled);
        await activate(owner, button(owner, 'Cancel booking'));
        await status(owner, 'Cancelled');
        await other.goto(search);
        await availability(other, future, 'Available', ['reserve'], 'cancelled');
        await other.getByRole('button', {name: /Book T19 demo room, Fictional campus, at 11:00/}).focus();
        await save(other, '09-student-reservation-search.png');
        await book(other, future);
        await save(other, '01-future-reservation.png');
        console.log('FR-01/02/05 passed. Filtered search and JSON agreed, Staff added and edited a room and added, blocked and reopened a slot. Cancellation restored availability for a second Student.');

        const attended = await book(owner, slots.checkIn);
        const noShow = await book(owner, slots.noShow);
        const race = await book(owner, slots.race);
        const releaseForm = {vacancy_confirmed: 'on', reason: 'Room vacant on inspection.'};
        assert.equal((await post(owner, attended + 'check-in/')).status(), 409);
        assert.equal((await post(staff, release(noShow), releaseForm)).status(), 409);

        await setClock('10:14:59.999');
        assert.equal((await post(other, attended + 'check-in/')).status(), 404);
        await owner.goto(attended);
        await activate(owner, button(owner, 'Check in'));
        await status(owner, 'Checked In');
        await save(owner, '02-in-window-check-in.png');
        await setClock('10:15:00');
        assert.equal((await post(owner, noShow + 'check-in/')).status(), 409);
        assert.equal((await post(staff, release(attended), releaseForm)).status(), 409);
        console.log('V-05 / FR-03 passed. Early, late and non-owner check-in rejected. Owner checked in one millisecond before the cutoff.');

        for (const booking of [noShow, race]) {
            await staff.goto(schedule);
            await activate(staff, staff.locator('a[href="' + release(booking) + '"]'));
            const vacancy = staff.getByLabel('Confirm the room is vacant');
            assert.equal((await post(other, release(booking), releaseForm)).status(), 403);
            assert.equal((await post(staff, release(booking), {reason: releaseForm.reason})).status(), 400);
            await tabTo(staff, vacancy);
            await staff.keyboard.press('Space');
            assert.equal(await vacancy.isChecked(), true);
            await type(staff, staff.getByLabel('No-show reason'), releaseForm.reason);
            await activate(staff, button(staff, 'Release reservation'));
            await status(staff, 'Released');
            await message(staff, 'staff_demo');
            await message(staff, releaseForm.reason);
            assert.match(await staff.locator('dd time').getAttribute('datetime'), /T10:15:00/);
        }
        await save(staff, '03-vacancy-release-audit.png');
        console.log('V-06 / FR-04 passed. Early release, missing vacancy confirmation and release of a checked-in booking were rejected. Staff released two no-shows at the cutoff.');

        await setClock('10:20:00');
        await owner.goto(search);
        assert.equal(await submit(owner, claim(slots.noShow)).count(), 0);
        assert.equal((await post(owner, claim(slots.noShow))).status(), 409);
        await availability(owner, slots.noShow, 'Unavailable', [], 'release-original-owner');
        await other.goto(search);
        await availability(other, slots.noShow, 'Available to claim', ['claim'], 'release-different-student');
        await submit(other, claim(slots.noShow)).waitFor();
        await save(other, '04-claim-eligibility.png');
        await activate(other, submit(other, claim(slots.noShow)));
        await status(other, 'Checked In');
        assert.match(await other.locator('main').innerText(), /11:00 AM/);
        await save(other, '05-claimed-remainder.png');
        await Promise.all([other.goto(search), competitor.goto(search)]);
        await Promise.all([other, competitor].map(page => submit(page, claim(slots.race)).waitFor()));
        const responses = await Promise.all([other, competitor].map(page => post(page, claim(slots.race))));
        const raceStatuses = responses.map(response => response.status()).sort();
        assert.deepEqual(raceStatuses, [302, 409]);
        await owner.goto(noShow);
        await status(owner, 'Released');
        await save(owner, '06-original-owner-release.png');
        console.log('V-07 / FR-04 passed. Different Student checked in for the remainder through 11:00, the original owner was denied, and competing claims returned ' + raceStatuses.join(' and ') + '.');

        await activate(owner, link(owner, 'My bookings'));
        await activate(owner, link(owner, 'Student Dashboard'));
        await activate(owner, button(owner, 'Logout'));
        await owner.waitForURL('**/accounts/login/');
        assert.equal((await owner.request.get('/bookings/', {maxRedirects: 0})).status(), 302);
        assert.equal((await owner.request.get(api)).status(), 403);
        console.log('V-08 / FR-06 passed. Both roles signed in. Cross-Student detail and writes, Student Staff routes, and availability after sign-out were denied.');
        console.log('V-11 passed. Rehearsed a future reservation, check-in before minute 15, and vacancy-confirmed release followed by another Student claim.');
        await fs.writeFile(path.join(evidence, 'availability-and-responses.json'),
            JSON.stringify({snapshots, sameSlotClaimResponses: responses.map(response => ({
                status: response.status(), location: response.headers().location,
            }))}, null, 2) + '\n');
        console.log('Date input method: ' + (process.env.BN332_T19_KEYBOARD_DATES ? 'keyboard entry on native date controls' : 'browser automation filled native date controls'));
        console.log('Chrome ' + browser.version() + ' browser walkthrough passed.');
    } finally {
        await browser.close();
    }
}

main().catch(error => { console.error(error); process.exitCode = 1; });

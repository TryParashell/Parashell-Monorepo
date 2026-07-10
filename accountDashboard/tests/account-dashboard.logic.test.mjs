import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { loadTsModule } from './support/load-ts-module.mjs';

const plansModule = loadTsModule('accountDashboard/lib/plans.ts');
const titlesModule = loadTsModule('accountDashboard/lib/titles.ts');
const onboardingModule = loadTsModule('accountDashboard/lib/onboarding.ts');
const downloadsModule = loadTsModule('accountDashboard/lib/downloads.ts');
const countriesModule = loadTsModule('accountDashboard/lib/countries.ts');

const expectedPlans = [
  ['free', 'Hobby', 0, 5],
  ['pro', 'Pro', 20, 20],
  ['power', 'Power', 50, 50],
  ['ultra', 'Ultra', 200, 200],
];

const validTitles = ['Mr', 'Mrs', 'Ms', 'Mx', 'Dr'];
const invalidTitles = ['', 'mr', 'MR', 'Prof', 'Doctor', 'Mx.', 'Dr ', ' Ms', 'Sir', 'Madam'];

const profileCases = [
  [{ firstName: 'Ada', lastName: 'Lovelace', country: 'GB' }, true],
  [{ firstName: 'Grace', lastName: 'Hopper', country: 'US' }, true],
  [{ firstName: 'Linus', lastName: 'Torvalds', country: 'FI' }, true],
  [{ firstName: '', lastName: 'Hopper', country: 'US' }, false],
  [{ firstName: 'Grace', lastName: '', country: 'US' }, false],
  [{ firstName: 'Grace', lastName: 'Hopper', country: '' }, false],
  [{ firstName: null, lastName: 'Hopper', country: 'US' }, false],
  [{ firstName: 'Grace', lastName: null, country: 'US' }, false],
  [{ firstName: 'Grace', lastName: 'Hopper', country: null }, false],
  [{ firstName: undefined, lastName: 'Hopper', country: 'US' }, false],
  [{ firstName: 'Grace', lastName: undefined, country: 'US' }, false],
  [{ firstName: 'Grace', lastName: 'Hopper', country: undefined }, false],
];

const platformCases = [
  ['windows', 'Windows', [['x64', 'win-64'], ['arm64', 'win-64'], ['unknown', 'win-64']]],
  ['mac', 'macOS', [['arm64', 'osx-arm64'], ['x64', 'osx-arm64'], ['unknown', 'osx-arm64']]],
  ['linux', 'Linux', [['x64', 'linux-64'], ['arm64', 'linux-aarch64'], ['unknown', 'linux-64']]],
];

const expectedCountries = [
  ['US', 'United States', '1'], ['CA', 'Canada', '1'], ['GB', 'United Kingdom', '44'], ['AU', 'Australia', '61'],
  ['NZ', 'New Zealand', '64'], ['IE', 'Ireland', '353'], ['FR', 'France', '33'], ['DE', 'Germany', '49'],
  ['IT', 'Italy', '39'], ['ES', 'Spain', '34'], ['PT', 'Portugal', '351'], ['NL', 'Netherlands', '31'],
  ['BE', 'Belgium', '32'], ['LU', 'Luxembourg', '352'], ['CH', 'Switzerland', '41'], ['AT', 'Austria', '43'],
  ['SE', 'Sweden', '46'], ['NO', 'Norway', '47'], ['DK', 'Denmark', '45'], ['FI', 'Finland', '358'],
  ['IS', 'Iceland', '354'], ['PL', 'Poland', '48'], ['CZ', 'Czechia', '420'], ['SK', 'Slovakia', '421'],
  ['HU', 'Hungary', '36'], ['RO', 'Romania', '40'], ['BG', 'Bulgaria', '359'], ['GR', 'Greece', '30'],
  ['TR', 'Türkiye', '90'], ['IL', 'Israel', '972'], ['AE', 'United Arab Emirates', '971'], ['SA', 'Saudi Arabia', '966'],
  ['IN', 'India', '91'], ['PK', 'Pakistan', '92'], ['BD', 'Bangladesh', '880'], ['LK', 'Sri Lanka', '94'],
  ['CN', 'China', '86'], ['JP', 'Japan', '81'], ['KR', 'South Korea', '82'], ['SG', 'Singapore', '65'],
  ['MY', 'Malaysia', '60'], ['TH', 'Thailand', '66'], ['ID', 'Indonesia', '62'], ['PH', 'Philippines', '63'],
  ['VN', 'Vietnam', '84'], ['ZA', 'South Africa', '27'], ['EG', 'Egypt', '20'], ['NG', 'Nigeria', '234'],
  ['KE', 'Kenya', '254'], ['MA', 'Morocco', '212'], ['BR', 'Brazil', '55'], ['AR', 'Argentina', '54'],
  ['CL', 'Chile', '56'], ['CO', 'Colombia', '57'], ['MX', 'Mexico', '52'], ['PE', 'Peru', '51'],
];

const invalidCountryCodes = ['', 'usa', 'XX', 'ZZ', '1', 'U1', 'UNITED STATES', '  US', 'US ', 'EU'];

describe('executable billing plan logic', () => {
  it('exports exactly the expected public plan count', () => {
    assert.equal(plansModule.PLANS.length, expectedPlans.length);
  });

  for (const [slug, name, price, credits] of expectedPlans) {
    describe(`${slug} lookup`, () => {
      it('returns the plan by slug', () => {
        assert.equal(plansModule.getPlanBySlug(slug)?.slug, slug);
      });

      it('preserves the public display name', () => {
        assert.equal(plansModule.getPlanBySlug(slug)?.name, name);
      });

      it('preserves the monthly price', () => {
        assert.equal(plansModule.getPlanBySlug(slug)?.price, price);
      });

      it('preserves included credits', () => {
        assert.equal(plansModule.getPlanBySlug(slug)?.includedCredits, credits);
      });

      it('uses a monthly interval', () => {
        assert.equal(plansModule.getPlanBySlug(slug)?.interval, 'month');
      });
    });
  }

  for (const invalid of ['', 'starter', 'enterprise', 'FREE', 'Pro', 'pro ']) {
    it(`returns undefined for invalid plan slug ${JSON.stringify(invalid)}`, () => {
      assert.equal(plansModule.getPlanBySlug(invalid), undefined);
    });
  }
});

describe('executable title and onboarding logic', () => {
  for (const title of validTitles) {
    it(`accepts valid title ${title}`, () => {
      assert.equal(titlesModule.isValidTitle(title), true);
    });
  }

  for (const title of invalidTitles) {
    it(`rejects invalid title ${JSON.stringify(title)}`, () => {
      assert.equal(titlesModule.isValidTitle(title), false);
    });
  }

  for (const [profile, expected] of profileCases) {
    it(`evaluates profile completion for ${JSON.stringify(profile)}`, () => {
      assert.equal(onboardingModule.isProfileComplete(profile), expected);
    });
  }
});

describe('executable download recommendation logic', () => {
  it('exports exactly the supported platform count', () => {
    assert.equal(downloadsModule.SUPPORTED_PLATFORMS.length, platformCases.length);
  });

  for (const [platformId, name, archCases] of platformCases) {
    describe(`${platformId} platform`, () => {
      it('looks up the platform config by id', () => {
        assert.equal(downloadsModule.getPlatformConfig(platformId)?.id, platformId);
      });

      it('preserves the platform display name', () => {
        assert.equal(downloadsModule.getPlatformConfig(platformId)?.name, name);
      });

      for (const [arch, targetId] of archCases) {
        it(`recommends ${targetId} for ${arch}`, () => {
          const config = downloadsModule.getPlatformConfig(platformId);
          assert.ok(config);
          assert.equal(downloadsModule.getRecommendedTargetId(config, arch), targetId);
        });
      }
    });
  }

  for (const invalid of ['ios', 'android', 'other', '', 'windows ']) {
    it(`returns undefined for unsupported platform ${JSON.stringify(invalid)}`, () => {
      assert.equal(downloadsModule.getPlatformConfig(invalid), undefined);
    });
  }
});

describe('executable country validation and lookup logic', () => {
  it('returns a large sorted country list', () => {
    const countries = countriesModule.listCountries();
    assert.ok(countries.length > 200);
    const names = countries.map((country) => country.name);
    assert.deepEqual(names, [...names].sort((a, b) => a.localeCompare(b)));
  });

  for (const [code, name, callingCode] of expectedCountries) {
    describe(`${code} country lookup`, () => {
      it('accepts the country code', () => {
        assert.equal(countriesModule.isValidCountryCode(code), true);
      });

      it('accepts lower-case user input by normalizing it', () => {
        assert.equal(countriesModule.isValidCountryCode(code.toLowerCase()), true);
      });

      it('returns the expected country name', () => {
        assert.equal(countriesModule.getCountryByCode(code)?.name, name);
      });

      it('returns the expected country calling code', () => {
        assert.equal(countriesModule.getCountryByCode(code)?.callingCode, callingCode);
      });

      it('normalizes lower-case lookup input', () => {
        assert.equal(countriesModule.getCountryByCode(code.toLowerCase())?.code, code);
      });
    });
  }

  for (const invalid of invalidCountryCodes) {
    it(`rejects invalid country code ${JSON.stringify(invalid)}`, () => {
      assert.equal(countriesModule.isValidCountryCode(invalid), false);
    });

    it(`does not return a country for ${JSON.stringify(invalid)}`, () => {
      assert.equal(countriesModule.getCountryByCode(invalid), undefined);
    });
  }
});
